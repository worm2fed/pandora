// The one boundary for journal.py's JSON: the decoded shapes of `status --json` and
// `position --stream <s> --json` (the trace and the folded dispositions included, HUD ADR
// 0007 amended, shipgate ADR 0014), the sidecar's homes and version, the smart constructors of the
// brands, the markers that tell an older journal.py (0.18's `nested_matches`, 0.21's
// `trace`), and the text of a journal run's failure (RunFailure itself is in the contract,
// because HudView stores it). journal.py prints snake_case keys; the decoded shapes are
// camelCase. Pure: no `$` here, so the decoders run in tests on the golden file.
// Never stored in $.state: register.tsx maps a decoded value into the stored view.
// One reader here is not journal.py's: the context figures in the engine's usage
// (`contextFiguresOf`, HUD ADR 0012), read tolerantly beside the strict decoders.

import type {
  AuthorizedBy,
  BranchName,
  ContextFigures,
  CriterionId,
  CriterionStatus,
  CurrentPhase,
  Decision,
  Disposition,
  EventSeq,
  FindingState,
  FoldedDisposition,
  GateMode,
  HandoffCap,
  IsoTime,
  Lifecycle,
  OutdatedSign,
  Phase,
  PhaseMark,
  ProjectPath,
  PublishAuthorization,
  PublishHoldReason,
  RaisedBy,
  RankedFile,
  Ranking,
  ReadFailure,
  RecordedRanking,
  ReviewRound,
  RunFailure,
  ShapeError,
  SignalLabel,
  SignalSource,
  SignalsGap,
  StreamName,
  TaskId,
  Trace,
  UsageKind,
  UsageReading,
  UsageWindows,
  Verdict,
  VerdictValue,
  Verify,
  VerifyOutcome,
  WorklogFrom,
} from '../types'
import {
  type Decoded,
  type Decoder,
  type JsonRecord,
  type Result,
  absurd,
  booleanOf,
  decodeList,
  decodeMember,
  decodeRecord,
  err,
  fail,
  numberOf,
  ok,
  recordOf,
  stringOf,
  stripControl,
} from './json'

// ---------------------------------------------------------------------------------------
// Smart constructors: one per brand, each holding the brand's one cast
// ---------------------------------------------------------------------------------------

/** A stream name: non-empty, no control character; null otherwise. */
export const streamName = (raw: string): StreamName | null =>
  // cast: the one way to a StreamName, after the check
  raw !== '' && !/[\u0000-\u001f\u007f-\u009f]/.test(raw) ? (raw as StreamName) : null

/** A branch name: non-empty, not a detached `HEAD`, no whitespace or control character; null otherwise. */
export const branchName = (raw: string): BranchName | null =>
  // cast: the one way to a BranchName, after the check
  raw !== '' && raw !== 'HEAD' && !/[\s\u0000-\u001f\u007f-\u009f]/.test(raw) ? (raw as BranchName) : null

/** An event seq: a non-negative safe integer; null otherwise. */
export const eventSeq = (raw: number): EventSeq | null =>
  // cast: the one way to an EventSeq, after the check
  Number.isSafeInteger(raw) && raw >= 0 ? (raw as EventSeq) : null

/** An ISO timestamp: text `Date.parse` reads; null otherwise. */
export const isoTime = (raw: string): IsoTime | null =>
  // cast: the one way to an IsoTime, after the check
  raw !== '' && !Number.isNaN(Date.parse(raw)) ? (raw as IsoTime) : null

/** A Build Plan task id (`T002`), as `check`'s grammar reads it; null otherwise. */
export const taskId = (raw: string): TaskId | null =>
  // cast: the one way to a TaskId, after the check
  /^T\d+$/.test(raw) ? (raw as TaskId) : null

/** A success criterion id (`SC-001`); null otherwise. */
export const criterionId = (raw: string): CriterionId | null =>
  // cast: the one way to a CriterionId, after the check
  /^SC-\d+$/.test(raw) ? (raw as CriterionId) : null

/** A ref the HUD will read: relative, inside the project, no `..` segment, no drive or scheme (journal.py `_is_safe_ref`). */
export function isSafeRef(path: string): boolean {
  if (!path || path.startsWith('/') || path.startsWith('\\')) return false
  if (/^[A-Za-z]:/.test(path) || /^[a-z]+:\/\//i.test(path)) return false
  return !path.split(/[\\/]/).some(segment => segment === '..')
}

/** A project-relative path the HUD may read (`isSafeRef`), `#fragment` dropped; null otherwise. */
export const projectPath = (raw: string): ProjectPath | null => {
  const path = raw.split('#')[0] ?? ''
  // cast: the one way to a ProjectPath, after the check
  return isSafeRef(path) ? (path as ProjectPath) : null
}

// ---------------------------------------------------------------------------------------
// The vocabularies the decoders accept: total tables, so a member added to a union in
// types/index.d.ts is a compile error here until the decoder knows it
// ---------------------------------------------------------------------------------------

/** Every stream lifecycle journal.py prints. */
export const LIFECYCLES: Readonly<Record<Lifecycle, true>> = { live: true, dormant: true, terminal: true }

/** Every phase mark journal.py prints. */
export const PHASE_MARKS: Readonly<Record<PhaseMark, true>> = { done: true, skipped: true, current: true, revisited: true, todo: true }

/** Every worklog source journal.py prints. */
export const WORKLOG_FROM: Readonly<Record<WorklogFrom, true>> = { event: true, name: true }

// ---------------------------------------------------------------------------------------
// `status --json`
// ---------------------------------------------------------------------------------------

/** One stream of the status brief. Which stream the session or the branch names is the brief's own word (`sessionMatch`, `branchMatch`). */
export interface StatusFeature {
  readonly stream: StreamName
  readonly lifecycle: Lifecycle
  /** Null when the stream has entered no phase yet. */
  readonly current: CurrentPhase | null
  /** The newest event's time; null for a stream with no event. */
  readonly lastEventAt: IsoTime | null
  /** Computed by journal.py, the same helper `mr-opened` uses. */
  readonly publish: PublishAuthorization
  /** The stream's kind (HUD ADR 0005, amendment A1); `work` from a shipgate that prints none. A lead stream's `publish` opens nothing: the gate reads `kind` first. */
  readonly kind: StreamKind
}

/**
 * The status brief: its streams, and which of them the session and the branch name. These
 * top-level names decide the binding; the decoder refuses a brief whose `sessionMatch` or
 * `branchMatch` names a stream absent from `features`.
 */
export interface StatusBrief {
  readonly features: readonly StatusFeature[]
  /** The live stream this session last wrote to; null when none. */
  readonly sessionMatch: StreamName | null
  /** The stream the branch names (the nested-branch rule applied when nested branches were passed); null when none. */
  readonly branchMatch: StreamName | null
  /** The live streams the nested branches name, newest first; [] when none was passed or none names a live stream. */
  readonly nestedMatches: readonly StreamName[]
  /** The handoff cap `settings.handoff.tokens` names (HUD ADR 0012); `Unknown` from a shipgate older than 0.56.0. */
  readonly cap: HandoffCap
}

// ---------------------------------------------------------------------------------------
// `position --stream <s> --json`
// ---------------------------------------------------------------------------------------

/** The stream's worklog and how `position` found it: journal.py's `worklog` and `worklog_from`, grouped (both null, or both set). */
export interface WorklogRef {
  readonly path: ProjectPath
  readonly from: WorklogFrom
}

/** The artifacts `position` classified with the configured homes, from the events that commit or work them. */
export interface PositionArtifacts {
  /** Null when no event names a worklog and no free slug-named one exists. */
  readonly worklog: WorklogRef | null
  /** The PRD the last `clarify-passed` names; null when none. */
  readonly prd: ProjectPath | null
  readonly adrs: readonly ProjectPath[]
}

/** The last verify-run that covered a task: its outcome and when it ran. */
export interface TaskVerify {
  readonly outcome: VerifyOutcome
  readonly at: IsoTime
}

/** One Build Plan task, parsed by journal.py with `check`'s grammar, with its journal state. */
export interface PositionTask {
  readonly id: TaskId
  /** The text after the id, up to the spaced dash before `file(s):`; null when the line has none (journal.py's grammar). */
  readonly title: string | null
  /** The nearest heading above the task inside the Build Plan; null when none. */
  readonly section: string | null
  readonly isTicked: boolean
  /** A `task-done` in this stream names the task. */
  readonly isDone: boolean
  /** The last verify-run that covered the task, pass or fail; null when none did. */
  readonly lastVerify: TaskVerify | null
}

/**
 * A stream's kind, as journal.py prints it since shipgate 0.58.0 (shipgate ADR 0053): a `lead`
 * stream runs child streams and has no go of its own; any other stream is a `work` stream. A
 * shipgate older than 0.58.0 prints no kind and has no lead stream.
 */
export type StreamKind = 'work' | 'lead'

/** Every fact the HUD draws for one stream, computed by journal.py (shipgate ADR 0009). */
export interface PositionDoc {
  readonly stream: StreamName
  /** The stream's kind (HUD ADR 0005, amendment A1); `work` from a shipgate that prints none. */
  readonly kind: StreamKind
  readonly version: number
  readonly lifecycle: Lifecycle
  /** Null when the stream has entered no phase yet. */
  readonly current: CurrentPhase | null
  readonly publish: PublishAuthorization
  readonly phases: Readonly<Record<Phase, PhaseMark>>
  readonly artifacts: PositionArtifacts
  /** Null when the stream has no worklog; [] when its worklog lists no task. */
  readonly tasks: readonly PositionTask[] | null
  /** Every gate decision, in seq order (oldest first), each with its real `seq`. */
  readonly decisions: readonly Decision[]
  /** The stream's last verify-run (`last_verify`, the fold's value); null when none. */
  readonly lastVerify: Verify | null
  /** The stream's last review verdict; null when none. */
  readonly verdict: Verdict | null
  /** The rankings and the signals gaps `position` picked (HUD ADR 0007, amended). */
  readonly trace: Trace
  /** Each finding key's current state (shipgate ADR 0014); {} when none was recorded. */
  readonly dispositions: Readonly<Record<string, FoldedDisposition>>
}

// ---------------------------------------------------------------------------------------
// The sidecar's homes
// ---------------------------------------------------------------------------------------

/**
 * The artifact homes: shipgate's defaults overlaid key by key with the sidecar's
 * `artifact_homes`, as journal.py merges them. Only the refresh trigger reads them: does a
 * Write land in a home? The journal classifies the artifacts itself.
 */
export interface SidecarHomes {
  readonly globs: readonly string[]
}

/** shipgate's homes by kind (journal.py DEFAULT_ARTIFACT_HOMES), the table a sidecar overlays key by key. */
const DEFAULT_ARTIFACT_HOMES: Readonly<Record<string, string>> = { prd: 'docs/prd/*.md', adr: 'docs/adr/*.md', worklog: 'docs/prd/*.worklog.md' }

/** shipgate's own defaults (journal.py DEFAULT_ARTIFACT_HOMES): the homes before the sidecar is read. */
export const DEFAULT_HOMES: SidecarHomes = { globs: Object.values(DEFAULT_ARTIFACT_HOMES) }

// ---------------------------------------------------------------------------------------
// Decoders and run failures
// ---------------------------------------------------------------------------------------

/** Where JSON did not have the shape this HUD expects, never a default; a journal command's decoder reports it as a `BadShape`. */
export type JournalShapeError = ShapeError

/** journal.py's JSON in another shape than this HUD decodes, as a run failure. */
export type BadShape = Extract<RunFailure, { readonly kind: 'BadShape' }>

/**
 * Why a journal command's JSON gave no value: journal.py is older than MIN_SHIPGATE_VERSION
 * (`Outdated`, a marker missing: 0.18's in `status`, 0.21's in `position`), or the JSON has
 * another shape (`BadShape`). The decoders of journal.py's commands return it, so a run
 * passes it on as it is.
 */
export type DecodeFailure = Extract<RunFailure, { readonly kind: 'Outdated' | 'BadShape' }>

/**
 * The oldest shipgate whose journal.py prints what this HUD decodes (`position` with its
 * `trace`, `dispositions` and the verdict's `round`, `nested_matches`, `publish`,
 * `lifecycle`, `current`). An older one is a known state (`Outdated`), told by one of three
 * signs (`OutdatedSign`).
 */
export const MIN_SHIPGATE_VERSION = '0.21.0'

/**
 * Does `status --json`'s JSON carry the 0.18 marker: an object with an own top-level
 * `nested_matches` key, whatever its value? From 0.18.0 on, journal.py always prints the key
 * (shipgate ruling R3), so an object without it is an older journal.py. Not an object: no
 * answer about the version, so true here and a `BadShape` at `$` in `decodeStatus`.
 */
export function hasStatusMarker(raw: unknown): boolean {
  const record = recordOf(raw)
  return record === null || field(record, 'nested_matches') !== undefined
}

/**
 * Does `position --json`'s JSON carry the 0.21 marker: an object with an own top-level `trace`
 * key, whatever its value? From 0.21.0 on, journal.py always prints the key, so an object
 * without it is an older journal.py, which cannot give the trace. Not an object: no answer
 * about the version, so true here and a `BadShape` at `$` in `decodePosition`.
 */
export function hasPositionMarker(raw: unknown): boolean {
  const record = recordOf(raw)
  return record === null || field(record, 'trace') !== undefined
}

/** A shape decoder's failure as a journal run's: a `BadShape`. */
const asBadShape = <A>(decoded: Result<JournalShapeError, A>): Result<BadShape, A> => (decoded.ok ? decoded : err({ kind: 'BadShape', error: decoded.error }))

/** The most characters of a journal run's own text (stderr, a parser message) one failure line carries. */
const FAILURE_DETAIL_LIMIT = 200

/** Text as one line: control characters and runs of whitespace as one space, trimmed, cut to the detail limit. */
const oneLine = (text: string): string => {
  const line = text.replace(/[\s\u0000-\u001f\u007f-\u009f]+/g, ' ').trim()
  const chars = [...line]
  return chars.length <= FAILURE_DETAIL_LIMIT ? line : `${chars.slice(0, FAILURE_DETAIL_LIMIT - 1).join('')}…`
}

/** The last non-blank line of a process's stderr, as one line: a Python error ends with its cause. */
const lastLine = (stderr: string): string => oneLine(stderr.split(/\r?\n/).filter(line => line.trim() !== '').at(-1) ?? '')

/**
 * A read failure as one line the pane (from a stored `HudView.Failed`) and the hold text show,
 * built when drawn. An outdated journal.py is no read failure: `outdatedText` names its sign.
 */
export function failureText(failure: ReadFailure): string {
  switch (failure.kind) {
    case 'Cut':
      return 'the journal read was cut before it finished'
    case 'CannotStart':
      return `journal.py did not start: ${oneLine(failure.message)}`
    case 'Exited': {
      const cause = lastLine(failure.stderr)
      return cause === '' ? `journal.py exited ${failure.exitCode}` : `journal.py exited ${failure.exitCode}: ${cause}`
    }
    case 'Truncated':
      return 'journal.py printed more output than the HUD reads'
    case 'NotJson':
      return `journal.py printed no JSON: ${oneLine(failure.message)}`
    case 'BadShape':
      return `journal.py printed a shape this HUD does not read at ${oneLine(failure.error.path)} (expected ${oneLine(failure.error.expected)})`
    default:
      return absurd(failure)
  }
}

/**
 * How a run showed that journal.py is older than MIN_SHIPGATE_VERSION, as one line the pane's
 * `Outdated` notice shows under its message, built when drawn: the argument argparse refused
 * (cut to one line), the missing `nested_matches` key, or the missing `trace` key.
 */
export function outdatedText(sign: OutdatedSign): string {
  switch (sign.kind) {
    case 'UnknownArgument':
      return `journal.py does not know ${oneLine(sign.argument)}`
    case 'MissingMarker':
      return 'journal.py status --json printed no nested_matches key'
    case 'MissingTrace':
      return 'journal.py position --json printed no trace key'
    default:
      return absurd(sign)
  }
}

// ---------------------------------------------------------------------------------------
// The field decoders: each fails with the path it stopped at
// ---------------------------------------------------------------------------------------

/** Every phase, in the vocabulary journal.py prints (PHASES). */
const PHASE_NAMES: Readonly<Record<Phase, true>> = {
  workspace: true,
  'route-and-map': true,
  explore: true,
  clarify: true,
  design: true,
  implement: true,
  review: true,
  capture: true,
}

const PUBLISH_KINDS: Readonly<Record<PublishAuthorization['kind'], true>> = { held: true, authorized: true }
const AUTHORIZED_BY: Readonly<Record<AuthorizedBy, true>> = { 'review-verdict': true, 'gate-decision': true }
const HOLD_REASONS: Readonly<Record<PublishHoldReason, true>> = { 'security-review': true, 'builtin-finding': true, 'not-ready': true }
const RAISED_BY: Readonly<Record<RaisedBy, true>> = { user: true, orchestrator: true }
const GATE_MODES: Readonly<Record<GateMode, true>> = { ask: true, executive: true }
const VERIFY_OUTCOMES: Readonly<Record<VerifyOutcome, true>> = { pass: true, fail: true }
const VERDICT_VALUES: Readonly<Record<VerdictValue, true>> = { ready: true, 'not-ready': true }
const CRITERION_STATUSES: Readonly<Record<CriterionStatus, true>> = { met: true, unmet: true }
const DISPOSITIONS: Readonly<Record<Disposition, true>> = { fixed: true, rejected: true, deferred: true }
const FINDING_STATES: Readonly<Record<FindingState, true>> = { fixing: true, fixed: true, rejected: true, deferred: true }
const STREAM_KINDS: Readonly<Record<StreamKind, true>> = { work: true, lead: true }

/** The path of `key` under `path`: `.key` for a plain name, `["key"]` for any other text. */
const keyPath = (path: string, key: string): string => (/^[A-Za-z_][A-Za-z0-9_-]*$/.test(key) ? `${path}.${key}` : `${path}[${JSON.stringify(key)}]`)

/** The record's own value at `key`: undefined when absent (never one of Object's own members). */
const field = (raw: JsonRecord, key: string): unknown => (Object.hasOwn(raw, key) ? raw[key] : undefined)

/** The record's value at `key` decoded, its failure at `<path>.<key>`. */
const fieldOf = <A>(raw: JsonRecord, path: string, key: string, decode: Decoder<A>): Decoded<A> => decode(field(raw, key), keyPath(path, key))

/** A decoder that also takes null. A missing key is still the inner decoder's failure: absent is not null. */
const nullable =
  <A>(decode: Decoder<A>): Decoder<A | null> =>
  (value, path) => {
    if (value === null) return ok(null)
    const one = decode(value, path)
    return one.ok || one.error.path !== path ? one : fail(path, `${one.error.expected} or null`)
  }

/** A member of a closed vocabulary. */
const member =
  <K extends string>(table: Readonly<Record<K, true>>, expected: string): Decoder<K> =>
  (value, path) =>
    decodeMember(table, value, path, expected)

/** Text through a smart constructor: its brand, or the failure. */
const branded =
  <A>(make: (raw: string) => A | null, expected: string): Decoder<A> =>
  (value, path) => {
    const text = stringOf(value)
    const made = text === null ? null : make(text)
    return made === null ? fail(path, expected) : ok(made)
  }

/** A list of `decode`'s values. */
const listing =
  <A>(decode: Decoder<A>): Decoder<readonly A[]> =>
  (value, path) =>
    decodeList(value, path, decode)

const decodeText: Decoder<string> = (value, path) => {
  const text = stringOf(value)
  return text === null ? fail(path, 'text') : ok(text)
}

const decodeBoolean: Decoder<boolean> = (value, path) => {
  const flag = booleanOf(value)
  return flag === null ? fail(path, 'true or false') : ok(flag)
}

const decodeSeq: Decoder<EventSeq> = (value, path) => {
  const number = numberOf(value)
  const seq = number === null ? null : eventSeq(number)
  return seq === null ? fail(path, 'an event seq') : ok(seq)
}

const decodeVersion: Decoder<number> = (value, path) => {
  const version = numberOf(value)
  return version !== null && Number.isSafeInteger(version) && version >= 0 ? ok(version) : fail(path, 'a stream version')
}

const decodeStream = branded(streamName, 'a stream name')
const decodeTime = branded(isoTime, 'an ISO time')
/** R5: journal.py drops an unsafe ref; one that gets through is a shape error, never read. */
const decodeRef = branded(projectPath, 'a safe project-relative path')
const decodeLifecycle = member(LIFECYCLES, 'live, dormant or terminal')

/** R2: a task line with no title prints null, never empty text. */
const decodeTitle: Decoder<string> = (value, path) => {
  const title = stringOf(value)
  return title === null || title === '' ? fail(path, 'a title') : ok(title)
}

const decodeCurrent: Decoder<CurrentPhase> = (value, path) => {
  const raw = decodeRecord(value, path)
  if (!raw.ok) return raw
  const phase = fieldOf(raw.value, path, 'phase', member(PHASE_NAMES, 'a phase'))
  if (!phase.ok) return phase
  const enteredAt = fieldOf(raw.value, path, 'entered_at', decodeTime)
  if (!enteredAt.ok) return enteredAt
  const isImplied = fieldOf(raw.value, path, 'implied', decodeBoolean)
  if (!isImplied.ok) return isImplied
  return ok({ phase: phase.value, enteredAt: enteredAt.value, isImplied: isImplied.value })
}

/**
 * Why a held stream holds (shipgate 0.61.0; HUD ADR 0005, amendment B1): absent is a stream
 * that lacks review, as a shipgate older than 0.61.0 prints every hold; the three names are
 * themselves. Any other value is a shape error, null included (absent is not null), so the
 * read fails and the gate holds with no recording answer.
 */
const decodeHoldReason: Decoder<PublishHoldReason | null> = (value, path) =>
  value === undefined ? ok(null) : decodeMember(HOLD_REASONS, value, path, "'security-review', 'builtin-finding' or 'not-ready'")

const decodePublish: Decoder<PublishAuthorization> = (value, path) => {
  const raw = decodeRecord(value, path)
  if (!raw.ok) return raw
  const kind = fieldOf(raw.value, path, 'kind', member(PUBLISH_KINDS, "'held' or 'authorized'"))
  if (!kind.ok) return kind
  switch (kind.value) {
    case 'held': {
      const reason = fieldOf(raw.value, path, 'reason', decodeHoldReason)
      if (!reason.ok) return reason
      return ok(reason.value === null ? { kind: 'held' } : { kind: 'held', reason: reason.value })
    }
    case 'authorized': {
      const by = fieldOf(raw.value, path, 'by', member(AUTHORIZED_BY, "'review-verdict' or 'gate-decision'"))
      if (!by.ok) return by
      const seq = fieldOf(raw.value, path, 'seq', decodeSeq)
      if (!seq.ok) return seq
      const at = fieldOf(raw.value, path, 'at', decodeTime)
      if (!at.ok) return at
      return ok({ kind: 'authorized', by: by.value, seq: seq.value, at: at.value })
    }
    default:
      return absurd(kind.value)
  }
}

// ---------------------------------------------------------------------------------------
// `status --json`
// ---------------------------------------------------------------------------------------

/** The time of the newest event (`last_event.ts`). */
const decodeLastEvent: Decoder<IsoTime> = (value, path) => {
  const raw = decodeRecord(value, path)
  return raw.ok ? fieldOf(raw.value, path, 'ts', decodeTime) : raw
}

/**
 * A stream's `kind` (shipgate 0.58.0; HUD ADR 0005, amendment A1): absent is `work`, a shipgate
 * older than 0.58.0 that has no lead stream; `"work"` and `"lead"` are themselves. Any other
 * value is a shape error, null included (absent is not null), so the read fails and the gate
 * holds: a kind the HUD cannot read never passes a publish.
 */
const decodeKind: Decoder<StreamKind> = (value, path) => (value === undefined ? ok('work') : decodeMember(STREAM_KINDS, value, path, "'work' or 'lead'"))

const decodeFeature: Decoder<StatusFeature> = (value, path) => {
  const raw = decodeRecord(value, path)
  if (!raw.ok) return raw
  const stream = fieldOf(raw.value, path, 'stream', decodeStream)
  if (!stream.ok) return stream
  const lifecycle = fieldOf(raw.value, path, 'lifecycle', decodeLifecycle)
  if (!lifecycle.ok) return lifecycle
  const current = fieldOf(raw.value, path, 'current', nullable(decodeCurrent))
  if (!current.ok) return current
  const lastEventAt = fieldOf(raw.value, path, 'last_event', nullable(decodeLastEvent))
  if (!lastEventAt.ok) return lastEventAt
  const publish = fieldOf(raw.value, path, 'publish', decodePublish)
  if (!publish.ok) return publish
  const kind = fieldOf(raw.value, path, 'kind', decodeKind)
  if (!kind.ok) return kind
  return ok({ stream: stream.value, lifecycle: lifecycle.value, current: current.value, lastEventAt: lastEventAt.value, publish: publish.value, kind: kind.value })
}

/** H1: a top-level match is a stream the brief lists, or null. */
const listedIn =
  (features: readonly StatusFeature[]): Decoder<StreamName | null> =>
  (value, path) => {
    const named = nullable(decodeStream)(value, path)
    if (!named.ok || named.value === null) return named
    const stream = named.value
    return features.some(feature => feature.stream === stream) ? named : fail(path, 'a stream listed in $.features, or null')
  }

/** The cap before a status brief gives one, and from a shipgate that prints no `settings.handoff.tokens`. */
export const UNKNOWN_CAP: HandoffCap = { kind: 'Unknown' }

/** One step down the cap's path: absent is `Unknown`; present, an object whose `key` `decode` reads. */
const capUnder =
  (key: string, decode: Decoder<HandoffCap>): Decoder<HandoffCap> =>
  (value, path) => {
    if (value === undefined) return ok(UNKNOWN_CAP)
    const raw = decodeRecord(value, path)
    return raw.ok ? fieldOf(raw.value, path, key, decode) : raw
  }

/** `settings.handoff.tokens`: absent is `Unknown`, null is `Off`, an integer above 0 is the cap (no upper bound, as `decodeReviewRound`). */
const decodeCapTokens: Decoder<HandoffCap> = (value, path) => {
  if (value === undefined) return ok(UNKNOWN_CAP)
  if (value === null) return ok({ kind: 'Off' })
  const tokens = numberOf(value)
  return tokens !== null && Number.isInteger(tokens) && tokens > 0 ? ok({ kind: 'Tokens', tokens }) : fail(path, 'a cap in tokens (an integer above 0) or null')
}

/**
 * The handoff cap from the brief's `settings` (HUD ADR 0012), read at `settings.handoff.tokens`
 * only: an integer above 0 is `Tokens`, null is `Off`. An absent `settings`, `settings.handoff`
 * or `tokens` key is `Unknown`: shipgate before 0.56.0 prints no `tokens`, and prints a
 * `handoff` entry without it for a bad setting. Any other `tokens` value is a shape error at
 * `$.settings.handoff.tokens`; a `settings` or `handoff` present but no object is a shape error
 * at its own path. Every other key of `settings` stays unread.
 */
const decodeHandoffCap: Decoder<HandoffCap> = capUnder('handoff', capUnder('tokens', decodeCapTokens))

/**
 * The status brief from `status --json`. The 0.18 marker is looked for first
 * (`hasStatusMarker`), before any other key is decoded: an older journal.py's brief also lacks
 * keys this HUD reads per feature (`publish`, `lifecycle`), which must not report it as a
 * `BadShape`. No marker is `Outdated` (`MissingMarker`); with the marker, a missing or
 * mistyped key is a `BadShape` (`decodeBrief`), never a default.
 */
export function decodeStatus(raw: unknown): Result<DecodeFailure, StatusBrief> {
  if (!hasStatusMarker(raw)) return err({ kind: 'Outdated', sign: { kind: 'MissingMarker' } })
  return asBadShape(decodeBrief(raw))
}

/**
 * The status brief's keys, decoded once the marker is found: a missing or mistyped key is an
 * error, never a default (one exception: the cap of a shipgate that prints no
 * `settings.handoff.tokens` is `Unknown`, `decodeHandoffCap`).
 */
function decodeBrief(raw: unknown): Result<JournalShapeError, StatusBrief> {
  const brief = decodeRecord(raw, '$')
  if (!brief.ok) return brief
  const features = fieldOf(brief.value, '$', 'features', listing(decodeFeature))
  if (!features.ok) return features
  const sessionMatch = fieldOf(brief.value, '$', 'session_match', listedIn(features.value))
  if (!sessionMatch.ok) return sessionMatch
  const branchMatch = fieldOf(brief.value, '$', 'branch_match', listedIn(features.value))
  if (!branchMatch.ok) return branchMatch
  // R3: always a list
  const nestedMatches = fieldOf(brief.value, '$', 'nested_matches', listing(decodeStream))
  if (!nestedMatches.ok) return nestedMatches
  const cap = fieldOf(brief.value, '$', 'settings', decodeHandoffCap)
  if (!cap.ok) return cap
  return ok({ features: features.value, sessionMatch: sessionMatch.value, branchMatch: branchMatch.value, nestedMatches: nestedMatches.value, cap: cap.value })
}

// ---------------------------------------------------------------------------------------
// `position --stream <s> --json`
// ---------------------------------------------------------------------------------------

/** Every phase's mark: all eight present, each in the vocabulary. */
const decodePhases: Decoder<Readonly<Record<Phase, PhaseMark>>> = (value, path) => {
  const raw = decodeRecord(value, path)
  if (!raw.ok) return raw
  const mark = (phase: Phase): Decoded<PhaseMark> => fieldOf(raw.value, path, phase, member(PHASE_MARKS, 'done, skipped, current, revisited or todo'))
  const workspace = mark('workspace')
  if (!workspace.ok) return workspace
  const routeAndMap = mark('route-and-map')
  if (!routeAndMap.ok) return routeAndMap
  const explore = mark('explore')
  if (!explore.ok) return explore
  const clarify = mark('clarify')
  if (!clarify.ok) return clarify
  const design = mark('design')
  if (!design.ok) return design
  const implement = mark('implement')
  if (!implement.ok) return implement
  const review = mark('review')
  if (!review.ok) return review
  const capture = mark('capture')
  if (!capture.ok) return capture
  return ok({
    workspace: workspace.value,
    'route-and-map': routeAndMap.value,
    explore: explore.value,
    clarify: clarify.value,
    design: design.value,
    implement: implement.value,
    review: review.value,
    capture: capture.value,
  })
}

/** The worklog and how it was found: both null, or both set. */
const worklogRefOf = (path: string, worklog: ProjectPath | null, from: WorklogFrom | null): Decoded<WorklogRef | null> => {
  const fromPath = keyPath(path, 'worklog_from')
  if (worklog === null) return from === null ? ok(null) : fail(fromPath, 'null beside no worklog')
  return from === null ? fail(fromPath, "'event' or 'name' beside a worklog") : ok({ path: worklog, from })
}

const decodeArtifacts: Decoder<PositionArtifacts> = (value, path) => {
  const raw = decodeRecord(value, path)
  if (!raw.ok) return raw
  const worklogPath = fieldOf(raw.value, path, 'worklog', nullable(decodeRef))
  if (!worklogPath.ok) return worklogPath
  const from = fieldOf(raw.value, path, 'worklog_from', nullable(member(WORKLOG_FROM, "'event' or 'name'")))
  if (!from.ok) return from
  const worklog = worklogRefOf(path, worklogPath.value, from.value)
  if (!worklog.ok) return worklog
  const prd = fieldOf(raw.value, path, 'prd', nullable(decodeRef))
  if (!prd.ok) return prd
  const adrs = fieldOf(raw.value, path, 'adrs', listing(decodeRef))
  if (!adrs.ok) return adrs
  return ok({ worklog: worklog.value, prd: prd.value, adrs: adrs.value })
}

const decodeTaskVerify: Decoder<TaskVerify> = (value, path) => {
  const raw = decodeRecord(value, path)
  if (!raw.ok) return raw
  const outcome = fieldOf(raw.value, path, 'outcome', member(VERIFY_OUTCOMES, "'pass' or 'fail'"))
  if (!outcome.ok) return outcome
  const at = fieldOf(raw.value, path, 'at', decodeTime)
  if (!at.ok) return at
  return ok({ outcome: outcome.value, at: at.value })
}

const decodeTask: Decoder<PositionTask> = (value, path) => {
  const raw = decodeRecord(value, path)
  if (!raw.ok) return raw
  const id = fieldOf(raw.value, path, 'id', branded(taskId, 'a task id (T and digits)'))
  if (!id.ok) return id
  const title = fieldOf(raw.value, path, 'title', nullable(decodeTitle))
  if (!title.ok) return title
  const section = fieldOf(raw.value, path, 'section', nullable(decodeText))
  if (!section.ok) return section
  const isTicked = fieldOf(raw.value, path, 'ticked', decodeBoolean)
  if (!isTicked.ok) return isTicked
  const isDone = fieldOf(raw.value, path, 'done', decodeBoolean)
  if (!isDone.ok) return isDone
  const lastVerify = fieldOf(raw.value, path, 'last_verify', nullable(decodeTaskVerify))
  if (!lastVerify.ok) return lastVerify
  return ok({ id: id.value, title: title.value, section: section.value, isTicked: isTicked.value, isDone: isDone.value, lastVerify: lastVerify.value })
}

const decodeDecision: Decoder<Decision> = (value, path) => {
  const raw = decodeRecord(value, path)
  if (!raw.ok) return raw
  const seq = fieldOf(raw.value, path, 'seq', decodeSeq)
  if (!seq.ok) return seq
  const gate = fieldOf(raw.value, path, 'gate', nullable(decodeText))
  if (!gate.ok) return gate
  const question = fieldOf(raw.value, path, 'question', nullable(decodeText))
  if (!question.ok) return question
  const decision = fieldOf(raw.value, path, 'decision', nullable(decodeText))
  if (!decision.ok) return decision
  const raisedBy = fieldOf(raw.value, path, 'raised_by', member(RAISED_BY, "'user' or 'orchestrator'"))
  if (!raisedBy.ok) return raisedBy
  const mode = fieldOf(raw.value, path, 'mode', nullable(member(GATE_MODES, "'ask' or 'executive'")))
  if (!mode.ok) return mode
  const at = fieldOf(raw.value, path, 'at', decodeTime)
  if (!at.ok) return at
  return ok({ seq: seq.value, gate: gate.value, question: question.value, decision: decision.value, raisedBy: raisedBy.value, mode: mode.value, at: at.value })
}

/** The ids a verify-run names that are task ids: journal.py keeps every string entry, and one that is no task id names no task. */
const taskIdsOf = (ids: readonly string[]): readonly TaskId[] =>
  ids.flatMap(raw => {
    const id = taskId(raw)
    return id === null ? [] : [id]
  })

const decodeVerify: Decoder<Verify> = (value, path) => {
  const raw = decodeRecord(value, path)
  if (!raw.ok) return raw
  const outcome = fieldOf(raw.value, path, 'outcome', member(VERIFY_OUTCOMES, "'pass' or 'fail'"))
  if (!outcome.ok) return outcome
  const ids = fieldOf(raw.value, path, 'task_ids', listing(decodeText))
  if (!ids.ok) return ids
  const at = fieldOf(raw.value, path, 'at', decodeTime)
  if (!at.ok) return at
  return ok({ outcome: outcome.value, taskIds: taskIdsOf(ids.value), at: at.value })
}

/** One key and its decoded value. */
type Entry<V> = readonly [string, V]

/** An object's entries, each value decoded, in order; the failure at the first value that does not decode. */
const decodeEntries = <V>(value: unknown, path: string, decode: Decoder<V>): Decoded<readonly Entry<V>[]> => {
  const raw = decodeRecord(value, path)
  if (!raw.ok) return raw
  return Object.entries(raw.value).reduce<Decoded<readonly Entry<V>[]>>((done, [key, item]) => {
    if (!done.ok) return done
    const one = decode(item, keyPath(path, key))
    if (!one.ok) return one
    const entry: Entry<V> = [key, one.value]
    return ok([...done.value, entry])
  }, ok([]))
}

/**
 * A verdict's criteria: each status in the vocabulary. journal.py keeps any key; one that is
 * no SC id names no criterion the PRD lists, so it is left out.
 */
const decodeCriteria: Decoder<Readonly<Partial<Record<CriterionId, CriterionStatus>>>> = (value, path) => {
  const entries = decodeEntries(value, path, member(CRITERION_STATUSES, "'met' or 'unmet'"))
  if (!entries.ok) return entries
  return ok(
    entries.value.reduce<Readonly<Partial<Record<CriterionId, CriterionStatus>>>>((criteria, [key, status]) => {
      const id = criterionId(key)
      return id === null ? criteria : { ...criteria, [id]: status }
    }, {}),
  )
}

/** A verdict's dispositions: any key (`<path>:<line or ?>`), each disposition in the vocabulary. */
const decodeDispositions: Decoder<Readonly<Record<string, Disposition>>> = (value, path) => {
  const entries = decodeEntries(value, path, member(DISPOSITIONS, "'fixed', 'rejected' or 'deferred'"))
  return entries.ok ? ok(Object.fromEntries(entries.value)) : entries
}

/** A verdict's `round`: how many verdicts the stream holds up to and including it, so 1 or more. */
const decodeRound: Decoder<number> = (value, path) => {
  const round = numberOf(value)
  return round !== null && Number.isSafeInteger(round) && round >= 1 ? ok(round) : fail(path, 'a round (an integer, 1 or more)')
}

/**
 * A verdict's own round, `review_round` (shipgate 0.52.0, #129): absent is a journal.py older
 * than 0.52.0 (`Unprinted`), null is a verdict that recorded none (`None`), an integer 0 or
 * more is the round (`Own`). Any other value is a shape error, as for the other strict keys.
 * journal.py sets no upper bound, so an integer past 2^53 is still a round, not a failure of
 * the whole position.
 */
const decodeReviewRound: Decoder<ReviewRound> = (value, path) => {
  if (value === undefined) return ok({ kind: 'Unprinted' })
  if (value === null) return ok({ kind: 'None' })
  const round = numberOf(value)
  return round !== null && Number.isInteger(round) && round >= 0 ? ok({ kind: 'Own', round }) : fail(path, 'a review round (an integer, 0 or more) or null')
}

const decodeVerdict: Decoder<Verdict> = (value, path) => {
  const raw = decodeRecord(value, path)
  if (!raw.ok) return raw
  const seq = fieldOf(raw.value, path, 'seq', decodeSeq)
  if (!seq.ok) return seq
  const at = fieldOf(raw.value, path, 'at', decodeTime)
  if (!at.ok) return at
  const verdict = fieldOf(raw.value, path, 'verdict', member(VERDICT_VALUES, "'ready' or 'not-ready'"))
  if (!verdict.ok) return verdict
  const criteria = fieldOf(raw.value, path, 'criteria', decodeCriteria)
  if (!criteria.ok) return criteria
  const dispositions = fieldOf(raw.value, path, 'dispositions', decodeDispositions)
  if (!dispositions.ok) return dispositions
  const note = fieldOf(raw.value, path, 'note', nullable(decodeText))
  if (!note.ok) return note
  const round = fieldOf(raw.value, path, 'round', decodeRound)
  if (!round.ok) return round
  const reviewRound = fieldOf(raw.value, path, 'review_round', decodeReviewRound)
  if (!reviewRound.ok) return reviewRound
  return ok({
    seq: seq.value,
    at: at.value,
    verdict: verdict.value,
    criteria: criteria.value,
    dispositions: dispositions.value,
    note: note.value,
    verdictCount: round.value,
    reviewRound: reviewRound.value,
  })
}

/** The event a value of `position` comes from: its `seq` and its time (`at`). */
type Stamp = SignalsGap

/**
 * An object's event stamp: `seq` and `at`, both strict. The folded dispositions, the recorded
 * rankings and the signals gaps are built on it; their other keys are their own.
 */
const decodeStamp: Decoder<Stamp> = (value, path) => {
  const raw = decodeRecord(value, path)
  if (!raw.ok) return raw
  const seq = fieldOf(raw.value, path, 'seq', decodeSeq)
  if (!seq.ok) return seq
  const at = fieldOf(raw.value, path, 'at', decodeTime)
  if (!at.ok) return at
  return ok({ seq: seq.value, at: at.value })
}

/** Text with its control characters out (`stripControl`): a label the pane draws carries no escape and no line break. */
const decodeCleanText: Decoder<string> = (value, path) => {
  const text = stringOf(value)
  return text === null ? fail(path, 'text') : ok(stripControl(text))
}

/**
 * A folded disposition's `label` (shipgate 0.22.0): text, control characters out, or null.
 * The one exception to "a missing key is an error": an absent `label` reads as null, because
 * a shipgate 0.21.0 journal.py prints none and the read floor stays 0.21.0. A present label
 * of another type is still a shape error.
 */
const labelOf = (raw: JsonRecord, path: string): Decoded<string | null> => {
  const value = field(raw, 'label')
  return value === undefined ? ok(null) : nullable(decodeCleanText)(value, keyPath(path, 'label'))
}

/** One folded disposition: its state in the vocabulary, the stamp of the event that decided it, and its label (`labelOf`). */
const decodeFoldedDisposition: Decoder<FoldedDisposition> = (value, path) => {
  const raw = decodeRecord(value, path)
  if (!raw.ok) return raw
  const state = fieldOf(raw.value, path, 'state', member(FINDING_STATES, "'fixing', 'fixed', 'rejected' or 'deferred'"))
  if (!state.ok) return state
  const stamp = decodeStamp(raw.value, path)
  if (!stamp.ok) return stamp
  const label = labelOf(raw.value, path)
  return label.ok ? ok({ state: state.value, ...stamp.value, label: label.value }) : label
}

/** The folded dispositions: any key (`<path>:<line or ?>`), each value strict. journal.py drops an out-of-vocabulary state, so one that gets through is a shape error. */
const decodeFoldedDispositions: Decoder<Readonly<Record<string, FoldedDisposition>>> = (value, path) => {
  const entries = decodeEntries(value, path, decodeFoldedDisposition)
  return entries.ok ? ok(Object.fromEntries(entries.value)) : entries
}

/**
 * The stream's position from `position --stream <s> --json`. The 0.21 marker is looked for
 * first (`hasPositionMarker`), before any other key is decoded: an older journal.py's
 * position also lacks other keys this HUD reads (`dispositions`, the verdict's `round`),
 * which must not report it as a `BadShape`. No marker is `Outdated` (`MissingTrace`); with
 * the marker, a missing or mistyped key is a `BadShape`, never a default. A journal.py older
 * than 0.18.0 has no `position`: argparse refuses it before any JSON is printed
 * (`UnknownArgument`, read from the run).
 */
export function decodePosition(raw: unknown): Result<DecodeFailure, PositionDoc> {
  if (!hasPositionMarker(raw)) return err({ kind: 'Outdated', sign: { kind: 'MissingTrace' } })
  return asBadShape(decodeDoc(raw))
}

/**
 * The position's keys decoded: a missing or mistyped key is an error, never a default (one
 * exception: a folded disposition's `label`, `labelOf`). journal.py drops unsafe refs; one that gets through anyway (an artifact path `projectPath`
 * refuses) is a shape error too.
 */
function decodeDoc(raw: unknown): Result<JournalShapeError, PositionDoc> {
  const doc = decodeRecord(raw, '$')
  if (!doc.ok) return doc
  const stream = fieldOf(doc.value, '$', 'stream', decodeStream)
  if (!stream.ok) return stream
  const version = fieldOf(doc.value, '$', 'version', decodeVersion)
  if (!version.ok) return version
  const lifecycle = fieldOf(doc.value, '$', 'lifecycle', decodeLifecycle)
  if (!lifecycle.ok) return lifecycle
  const current = fieldOf(doc.value, '$', 'current', nullable(decodeCurrent))
  if (!current.ok) return current
  const publish = fieldOf(doc.value, '$', 'publish', decodePublish)
  if (!publish.ok) return publish
  const kind = fieldOf(doc.value, '$', 'kind', decodeKind)
  if (!kind.ok) return kind
  const phases = fieldOf(doc.value, '$', 'phases', decodePhases)
  if (!phases.ok) return phases
  const artifacts = fieldOf(doc.value, '$', 'artifacts', decodeArtifacts)
  if (!artifacts.ok) return artifacts
  const tasks = fieldOf(doc.value, '$', 'tasks', nullable(listing(decodeTask)))
  if (!tasks.ok) return tasks
  const decisions = fieldOf(doc.value, '$', 'decisions', listing(decodeDecision))
  if (!decisions.ok) return decisions
  const lastVerify = fieldOf(doc.value, '$', 'last_verify', nullable(decodeVerify))
  if (!lastVerify.ok) return lastVerify
  const verdict = fieldOf(doc.value, '$', 'verdict', nullable(decodeVerdict))
  if (!verdict.ok) return verdict
  const trace = fieldOf(doc.value, '$', 'trace', decodeTrace)
  if (!trace.ok) return trace
  const dispositions = fieldOf(doc.value, '$', 'dispositions', decodeFoldedDispositions)
  if (!dispositions.ok) return dispositions
  return ok({
    stream: stream.value,
    kind: kind.value,
    version: version.value,
    lifecycle: lifecycle.value,
    current: current.value,
    publish: publish.value,
    phases: phases.value,
    artifacts: artifacts.value,
    tasks: tasks.value,
    decisions: decisions.value,
    lastVerify: lastVerify.value,
    verdict: verdict.value,
    trace: trace.value,
    dispositions: dispositions.value,
  })
}

// ---------------------------------------------------------------------------------------
// `position`'s `trace` (HUD ADR 0007, amended): the rankings and the signals gaps
// ---------------------------------------------------------------------------------------

const SIGNAL_LABELS: Readonly<Record<SignalLabel, true>> = { low: true, mid: true, high: true, top: true }
const SIGNAL_SOURCES: Readonly<Record<SignalSource, true>> = { graph: true, regex: true, none: true }

/**
 * The record's value at `key` decoded, or null when the key is absent: journal.py validates a
 * ranking's optional keys only when they are there (its `objects` rule kind), so an absent key
 * is as valid as null. A present key that does not decode is still the decoder's failure.
 */
const optionalFieldOf = <A>(raw: JsonRecord, path: string, key: string, decode: Decoder<A>): Decoded<A | null> =>
  field(raw, key) === undefined ? ok(null) : fieldOf(raw, path, key, nullable(decode))

const decodeLabel = member(SIGNAL_LABELS, "'low', 'mid', 'high' or 'top'")

/** One ranked file, to journal.py's contract: `path` required, each label optional, null or one of the four. */
const decodeRankedFile: Decoder<RankedFile> = (value, path) => {
  const raw = decodeRecord(value, path)
  if (!raw.ok) return raw
  const filePath = fieldOf(raw.value, path, 'path', decodeTitle)
  if (!filePath.ok) return filePath
  const fix = optionalFieldOf(raw.value, path, 'fix', decodeLabel)
  if (!fix.ok) return fix
  const churn = optionalFieldOf(raw.value, path, 'churn', decodeLabel)
  if (!churn.ok) return churn
  const fanIn = optionalFieldOf(raw.value, path, 'fan_in', decodeLabel)
  if (!fanIn.ok) return fanIn
  return ok({ path: filePath.value, fix: fix.value, churn: churn.value, fanIn: fanIn.value })
}

/**
 * A ranking to journal.py's contract (shipgate ADR 0013): `source` required; `unavailable`
 * (a reason) marks signals that were not computed; `files` optional, an empty list when absent.
 */
const decodeRanking: Decoder<Exclude<Ranking, { readonly kind: 'Unreadable' }>> = (value, path) => {
  const raw = decodeRecord(value, path)
  if (!raw.ok) return raw
  const source = fieldOf(raw.value, path, 'source', member(SIGNAL_SOURCES, "'graph', 'regex' or 'none'"))
  if (!source.ok) return source
  const unavailable = optionalFieldOf(raw.value, path, 'unavailable', decodeText)
  if (!unavailable.ok) return unavailable
  if (unavailable.value !== null) return ok({ kind: 'Unavailable', reason: unavailable.value })
  const files = optionalFieldOf(raw.value, path, 'files', listing(decodeRankedFile))
  if (!files.ok) return files
  return ok({ kind: 'Ranked', source: source.value, files: files.value ?? [] })
}

/**
 * A recorded `ranking` as the HUD draws it: decoded to journal.py's contract, or `Unreadable`
 * when it breaks that contract (a row written before shipgate 0.20.0 validated it). Never a
 * failed refresh: the value is history, not the journal's answer.
 */
export function rankingOf(value: unknown): Ranking {
  const decoded = decodeRanking(value, '$.ranking')
  return decoded.ok ? decoded.value : { kind: 'Unreadable' }
}

/**
 * A recorded ranking as `position` prints it: the envelope strict (`seq`, `at`, a `ranking`
 * key), the ranking itself verbatim, decoded by `rankingOf` (Unreadable when it breaks the
 * contract, never a failure).
 */
const decodeRecordedRanking: Decoder<RecordedRanking> = (value, path) => {
  const stamp = decodeStamp(value, path)
  if (!stamp.ok) return stamp
  const raw = decodeRecord(value, path)
  if (!raw.ok) return raw
  const ranking = field(raw.value, 'ranking')
  if (ranking === undefined) return fail(keyPath(path, 'ranking'), 'a recorded ranking')
  return ok({ ...stamp.value, ranking: rankingOf(ranking) })
}

/** One `signals-missing` deviation: its stamp, nothing more. */
const decodeSignalsGap: Decoder<SignalsGap> = decodeStamp

/**
 * `position`'s `trace`: values journal.py picked as recorded (HUD ADR 0007's rule, computed by
 * journal.py since 0.21.0). The newest `review-verdict` and `design-committed` that carry
 * `ranking` (null: none does), and every `signals-missing` deviation, oldest first.
 */
const decodeTrace: Decoder<Trace> = (value, path) => {
  const raw = decodeRecord(value, path)
  if (!raw.ok) return raw
  const reviewRanking = fieldOf(raw.value, path, 'review_ranking', nullable(decodeRecordedRanking))
  if (!reviewRanking.ok) return reviewRanking
  const designRanking = fieldOf(raw.value, path, 'design_ranking', nullable(decodeRecordedRanking))
  if (!designRanking.ok) return designRanking
  const signalsGaps = fieldOf(raw.value, path, 'signals_missing', listing(decodeSignalsGap))
  if (!signalsGaps.ok) return signalsGaps
  return ok({ reviewRanking: reviewRanking.value, designRanking: designRanking.value, signalsGaps: signalsGaps.value })
}

/** The trace of a stream with no event that records one. */
export const EMPTY_TRACE: Trace = { reviewRanking: null, designRanking: null, signalsGaps: [] }

/** The sidecar `version` this HUD knows (shipgate's `SIDECAR_VERSION`): it reads the keys of version 2. */
export const KNOWN_SIDECAR_VERSION = 2

/**
 * Does the sidecar declare that the project has no journal? True exactly when it is a plain
 * object with an own `db` key whose value is JSON null (shipgate ADR 0028, J2), the rule of
 * shipgate's hooks (`hooks/_common.declares_no_journal`). A missing `db` keeps the default
 * journal; a `db` of any other type (a string, `"null"` among them, a number, `false`, a list,
 * an object) is no declaration; a value that is not a plain object declares nothing.
 */
export function declaresNoJournal(raw: unknown): boolean {
  const sidecar = recordOf(raw)
  return sidecar !== null && Object.hasOwn(sidecar, 'db') && sidecar['db'] === null
}

/**
 * The sidecar's `version` when it is a safe integer higher than KNOWN_SIDECAR_VERSION: a newer
 * shipgate wrote it, and this HUD reads only the keys it knows. Null for the known version, a
 * lower or absent one, a value that is no safe integer, and a sidecar that is not an object.
 * Display only: the refresh runs either way.
 */
export function sidecarVersionOf(raw: unknown): number | null {
  const sidecar = recordOf(raw)
  const version = sidecar === null ? null : numberOf(field(sidecar, 'version'))
  return version !== null && Number.isSafeInteger(version) && version > KNOWN_SIDECAR_VERSION ? version : null
}

/**
 * The homes from the sidecar's JSON, over DEFAULT_HOMES: a sidecar with no `artifact_homes`
 * object keeps the defaults (as journal.py does); a non-string home is skipped; a sidecar
 * that is not an object is an error.
 */
export function decodeSidecarHomes(raw: unknown): Result<JournalShapeError, SidecarHomes> {
  const sidecar = decodeRecord(raw, '$')
  if (!sidecar.ok) return sidecar
  const homes = recordOf(field(sidecar.value, 'artifact_homes'))
  if (homes === null) return ok(DEFAULT_HOMES)
  const merged = Object.entries(homes).reduce<Readonly<Record<string, string>>>(
    (byKind, [kind, glob]) => (typeof glob === 'string' ? { ...byKind, [kind]: glob } : byKind),
    DEFAULT_ARTIFACT_HOMES,
  )
  return ok({ globs: Object.values(merged) })
}

// ---------------------------------------------------------------------------------------
// The engine's usage (HUD ADR 0012): not journal.py's, and read tolerantly
// ---------------------------------------------------------------------------------------

/**
 * The context figures in the engine's usage: `$.session.usage()`'s answer, or a
 * `session.measure` event. Reads `context.window` (a finite number above 0, else no figures:
 * null) and `context.tokens` (a finite number 0 or more; absent or any other value: null).
 * Every other key, known or unknown, is ignored: the live engine adds keys its declarations
 * lack, and a key it adds must never take the line away.
 */
export function contextFiguresOf(raw: unknown): ContextFigures | null {
  const usage = recordOf(raw)
  const context = usage === null ? null : recordOf(field(usage, 'context'))
  if (context === null) return null
  const window = numberOf(field(context, 'window'))
  if (window === null || window <= 0) return null
  const tokens = numberOf(field(context, 'tokens'))
  return { tokens: tokens !== null && tokens >= 0 ? tokens : null, window }
}

/** The engine's name of each window kind the HUD names (HUD ADR 0013). */
const ENGINE_KIND = { five_hour: 'FiveHour', seven_day: 'SevenDay', spend_limit: 'SpendLimit' } as const satisfies Readonly<Record<string, UsageKind>>

// a UsageKind with no engine name fails here, so a new kind cannot be dropped in silence
type UnnamedKind = Exclude<UsageKind, (typeof ENGINE_KIND)[keyof typeof ENGINE_KIND]>
const IS_EVERY_KIND_NAMED: [UnnamedKind] extends [never] ? true : never = true

const KIND_BY_NAME: ReadonlyMap<string, UsageKind> = new Map(Object.entries(ENGINE_KIND))

/** One `rateLimits` entry as a kind and its reading; null for an entry that is no object, of a kind the HUD cannot name, or with a share that is no finite number 0 or more. */
function usageEntryOf(raw: unknown): { readonly kind: UsageKind; readonly reading: UsageReading } | null {
  const entry = recordOf(raw)
  if (entry === null) return null
  const name = stringOf(field(entry, 'kind'))
  const kind = name === null ? undefined : KIND_BY_NAME.get(name)
  const percent = numberOf(field(entry, 'percentUsed'))
  if (kind === undefined || percent === null || percent < 0) return null
  const resetsText = stringOf(field(entry, 'resetsAt'))
  const resetsAt = resetsText === null ? Number.NaN : Date.parse(resetsText)
  return { kind, reading: { percent, resetsAt: Number.isNaN(resetsAt) ? null : resetsAt } }
}

/**
 * The usage windows in the engine's usage: `$.session.usage()`'s answer, or a `session.measure`
 * event (`rateLimits`). Read tolerantly, as `contextFiguresOf`: an absent or non-list
 * `rateLimits` is no window; an entry that does not read (`usageEntryOf`) is left out; of two
 * entries of one kind, the first that reads is kept; every unknown key is ignored.
 */
export function usageWindowsOf(raw: unknown): UsageWindows {
  const usage = recordOf(raw)
  const list = usage === null ? undefined : field(usage, 'rateLimits')
  if (!Array.isArray(list)) return {}
  return list.reduce<UsageWindows>((windows, raw) => {
    const entry = usageEntryOf(raw)
    if (entry === null || windows[entry.kind] !== undefined) return windows
    // a typed write per kind: a computed key of a union type would widen to an unchecked index
    const added: { [K in UsageKind]?: UsageReading } = {}
    added[entry.kind] = entry.reading
    return { ...windows, ...added }
  }, {})
}
