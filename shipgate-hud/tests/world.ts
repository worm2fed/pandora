// The world beneath the plugin, answered from memory: a journaled project whose journal.py
// answers `status` and `position` from the raw shapes in fixtures.ts (no `log`: the HUD runs
// none since 0.8.0). `claude plugin test`
// runs with no fs, process or network, so a test that drives session.start hooks these calls
// itself. Generic names only — public repository.

import { mock } from 'claude-code/testing'
import type { On, ProcessRunResult, RenderSurface, SessionMeasureInput, SessionRateLimit, SessionUsage, SessionUsageArgs } from 'claude-code'
import type { MockClock } from 'claude-code/testing'

import { ADR, EXAMPLE_FEATURE, EXAMPLE_POSITION, EXAMPLE_STREAM, PRD, SIDECAR, WORKLOG } from './fixtures'
import type { FeatureJson, PositionJson, StatusJson } from './fixtures'

export const BAND = {
  component: 'AbovePrompt' as const,
  // isCollapsed: a prop of newer engines (2.1.340 has it); an older engine's declarations accept
  // the extra key, because BAND.props is no fresh object literal where a test mounts the band
  props: { hasSurvey: false, isCollapsed: false, isWorking: false, maxRows: 10, bodyColumns: 120, scroll: { offset: 0, bodyRows: 9 }, view: {} },
}

export const PANE = {
  component: 'Pane' as const,
  requestId: 'shipgate-hud',
  props: { title: 'shipgate', isFocused: false, bodyColumns: 100, placement: 'dock' as const, scroll: { offset: 0, bodyRows: 40 }, view: {} },
}

/** This session's id, as the engine answers `$.session.id()`. */
export const SESSION_ID = 'session-a'

export const START = { cwd: '/tmp/project', surface: 'terminal' as const, isInteractive: true }

/** A process that exited 0 having printed `stdout`. */
export const ok = (stdout: string): { readonly value: ProcessRunResult } => ({
  value: { exitCode: 0, stdout, stderr: '', isStdoutTruncated: false, isStderrTruncated: false },
})

/** A process that exited 0 having printed `stdout`, as a whole result (for a fault: `exits(printed(…))`). */
export const printed = (stdout: string): ProcessRunResult => ({ exitCode: 0, stdout, stderr: '', isStdoutTruncated: false, isStderrTruncated: false })

/** A process that exited `exitCode` having printed `stderr`. */
export const exited = (exitCode: number, stderr: string): ProcessRunResult => ({ exitCode, stdout: '', stderr, isStdoutTruncated: false, isStderrTruncated: false })

/** What the engine rejects a `$.process.run` the person cut with: its own `) aborted` text. */
export const CUT_RUN = '$.process.run(python3) aborted'

/** argparse's usage error, as an older journal.py prints it for a flag or a subcommand it does not know. */
export const usageError = (line: string): ProcessRunResult =>
  exited(2, `usage: journal.py [-h] [--db PATH] COMMAND ...\njournal.py: error: ${line}\n`)

/** The session as the engine answers it beneath the plugin. */
export interface EngineWorld {
  /** The session root (`$.session.root()`). */
  readonly root: string
  /** Where the shell's `cd` has taken the session (`$.session.cwd()`). */
  readonly shell: string
  /** `$.session.id()`. */
  readonly sessionId: string
  /** `$.session.surfaces()`: where the session draws (none in a `-p` run). */
  readonly surfaces: readonly RenderSurface[]
}

/**
 * What every session needs answered beneath the plugin, journaled or not. The root is
 * START's, the shell is the root, the id is SESSION_ID and the session draws on the
 * terminal, unless `given` says otherwise. `moveSession` changes the id the engine answers
 * from then on, as `/clear`, `/resume` and `/branch` do; `clock` is the session's clock.
 * `statuses` holds the text of each `$.ui.status` call that reached the engine, in order
 * (undefined: the line cleared).
 */
export function engineWorld(
  on: On,
  given: Partial<EngineWorld> = {},
): {
  commands: string[]
  opened: string[]
  submitted: string[]
  prompts: Record<string, unknown>[]
  statuses: (string | undefined)[]
  moveSession: (id: string) => void
  clock: MockClock
} {
  const root = given.root ?? START.cwd
  let world: EngineWorld = { root, shell: given.shell ?? root, sessionId: given.sessionId ?? SESSION_ID, surfaces: given.surfaces ?? ['terminal'] }
  const commands: string[] = []
  const opened: string[] = []
  const submitted: string[] = []
  // every prompt.submit event that reached the engine, whole (origin, asUser, …)
  const prompts: Record<string, unknown>[] = []
  const statuses: (string | undefined)[] = []
  const clock = mock.clock(on)
  on('session.start', async (_$, e) => ({ cwd: e.cwd }))
  on('session.cwd', async () => ({ value: world.shell }))
  on('session.root', async () => ({ value: world.root }))
  on('session.id', async () => ({ value: world.sessionId }))
  on('session.surfaces', async () => ({ value: world.surfaces }))
  // The engine draws nothing of its own in the band: an empty box stands for that here.
  on('ui.render', { component: 'AbovePrompt' }, async ($, e) => {
    const { Box } = $.ui.resolve(e)
    return Box({ children: [] })
  })
  on('command.register', async (_$, e) => {
    commands.push(e.name)
    return { value: { command: e.name } }
  })
  on('ui.open', async (_$, e) => {
    opened.push(e.id)
    return { value: { isPlaced: true as const } }
  })
  on('prompt.submit', async (_$, e) => {
    submitted.push(e.text)
    prompts.push({ ...e })
    return { text: e.text }
  })
  on('ui.status', async (_$, e) => {
    statuses.push(e.text)
    return { value: undefined }
  })
  const moveSession = (id: string): void => {
    world = { ...world, sessionId: id }
  }
  return { commands, opened, submitted, prompts, statuses, moveSession, clock }
}

/**
 * `$.state` answered from memory, beneath the plugin: `reset()` empties it, as the engine does
 * on `/clear`, `/resume` and `/branch` (a value never written reads `undefined` at version 0).
 */
export function stateWorld(on: On): { reset: () => void } {
  const store = new Map<string, { readonly value: unknown; readonly version: number }>()
  const keyOf = (e: { readonly plugin: string; readonly key: string; readonly id?: string }): string => JSON.stringify([e.plugin, e.key, e.id ?? null])
  on('state.get', async (_$, e) => ({ value: store.get(keyOf(e)) ?? { value: undefined, version: 0 } }))
  on('state.set', async (_$, e) => {
    const version = (store.get(keyOf(e))?.version ?? 0) + 1
    store.set(keyOf(e), { value: e.value, version })
    return { value: { isSet: true as const, version } }
  })
  return { reset: () => store.clear() }
}

/** A project with no sidecar: every path is missing, every process run is recorded. */
export function bareWorld(on: On): { runs: string[][] } {
  const runs: string[][] = []
  on('fs.exists', async () => ({ value: false }))
  on('process.run', async (_$, e) => {
    runs.push([...e.argv])
    return ok('')
  })
  return { runs }
}

/** The value of the `--<name>=<value>` flags in an argv, in order. */
export const flagValues = (argv: readonly string[], name: string): readonly string[] =>
  argv.filter(arg => arg.startsWith(`--${name}=`)).map(arg => arg.slice(name.length + 3))

/**
 * `status --json` as journal.py answers it over `features`, for the flags of each run: the
 * session's stream from `drives` (session id → the stream it last wrote to), the stream the
 * `--branch` names (a stream named as the branch), and else journal.py's nested rule (1B):
 * the live streams the `--nested-branch`es name, newest first, bind only when they are one.
 */
export const statusOver =
  (features: readonly FeatureJson[], drives: Readonly<Record<string, string>> = {}) =>
  (argv: readonly string[]): StatusJson => {
    const listed = (name: string | undefined): string | null => (name !== undefined && features.some(f => f.stream === name) ? name : null)
    const session = flagValues(argv, 'session')[0]
    const own = listed(flagValues(argv, 'branch')[0])
    const lastAt = (stream: string): string => features.find(f => f.stream === stream)?.last_event?.ts ?? ''
    const nested = [...new Set(flagValues(argv, 'nested-branch'))]
      .filter(branch => features.some(f => f.stream === branch && f.lifecycle === 'live'))
      .sort((a, b) => lastAt(b).localeCompare(lastAt(a)))
    const branchMatch = own ?? (nested.length === 1 ? (nested[0] ?? null) : null)
    return {
      features,
      session_match: session === undefined ? null : listed(drives[session]),
      branch_match: branchMatch,
      nested_matches: nested,
    }
  }

/** The `settings.handoff` entry `status --json` prints from shipgate 0.56.0: the cap in tokens, or null for `off`. */
export interface HandoffJson {
  readonly value: string
  readonly source: string
  readonly path: string | null
  readonly tokens: number | null
}

/** `status` answers with the `settings.handoff` entry for a cap of `tokens` (null: `off`), as shipgate 0.56.0 prints it. */
export const withHandoff =
  (status: (argv: readonly string[]) => StatusJson, tokens: number | null) =>
  (argv: readonly string[]): StatusJson & { readonly settings: { readonly handoff: HandoffJson } } => ({
    ...status(argv),
    settings: { handoff: { value: tokens === null ? 'off' : String(tokens), source: 'project', path: '.claude/shipgate.json', tokens } },
  })

/**
 * `$.session.usage()`'s answer as the engine gives it: a context of `tokens` in `window`,
 * `tokens` left out when null (no response yet in the live window), and the usage windows
 * `rateLimits` (none unless given).
 */
export const usageOf = (tokens: number | null, window = 1000000, rateLimits: SessionRateLimit[] = []): SessionUsage => ({
  startedAt: 0,
  context: tokens === null ? { window } : { tokens, window, percent: Math.round((tokens / window) * 100) },
  rateLimits,
})

/** A `session.measure` event as the engine raises it after a main-thread turn: the context moved, and the windows when given. */
export const measureOf = (context: SessionMeasureInput['context'], rateLimits: SessionRateLimit[] = []): SessionMeasureInput => ({
  context,
  rateLimits,
  changed: rateLimits.length === 0 ? ['context'] : ['context', 'rateLimits'],
})

/**
 * The engine's usage beneath the plugin (HUD ADR 0012): `$.session.usage()` answered from
 * `answer()` at each call (a test may change it between calls; text: the engine refuses the
 * call with it), each call's arguments recorded (`usageReads`), and each `session.measure` event
 * that reached the engine recorded (`measured`), answered as core does: `{ changed }`.
 */
export function usageWorld(on: On, answer: () => SessionUsage | string): { usageReads: SessionUsageArgs[]; measured: SessionMeasureInput[] } {
  const usageReads: SessionUsageArgs[] = []
  const measured: SessionMeasureInput[] = []
  on('session.usage', async (_$, e) => {
    usageReads.push({ ...e })
    const usage = answer()
    return typeof usage === 'string' ? { deny: usage } : { value: usage }
  })
  on('session.measure', async (_$, e) => {
    measured.push(e)
    return { changed: e.changed }
  })
  return { usageReads, measured }
}

/** The journal a journaled world answers from. */
export interface JournalWorld {
  /** `status --json`'s answer to a run with this argv. */
  readonly status: (argv: readonly string[]) => StatusJson
  /** `position --stream <s> --json`'s answer; null: journal.py has no such stream (exit 1). */
  readonly position: (stream: string) => PositionJson | null
  /** The branch `git rev-parse --abbrev-ref HEAD` prints in `dir` (`git -C <dir>`; null: the session root); `HEAD` when detached. */
  readonly branch: (dir: string | null) => string
  /** The text the example worklog reads as. */
  readonly worklog: string
  /** The directory holding the sidecar; null: every directory holds one, so the session finds it at its own root. */
  readonly sidecarDir: string | null
  /** The sidecar's JSON as it reads at each read (a test may change it between refreshes). */
  readonly sidecar: () => unknown
}

/** The example checkout: one stream, named by the branch every checkout is on. */
export const EXAMPLE_JOURNAL: JournalWorld = {
  status: statusOver([EXAMPLE_FEATURE]),
  position: stream => ({ ...EXAMPLE_POSITION, stream }),
  branch: () => EXAMPLE_STREAM,
  worklog: WORKLOG,
  sidecarDir: null,
  sidecar: () => SIDECAR,
}

/** What a journaled world recorded: each process run's argv, the directory it ran in and the variables it set (same index), each path read, each path asked for. */
export interface JournalRecord {
  readonly runs: string[][]
  readonly cwds: (string | undefined)[]
  readonly envs: (Readonly<Record<string, string>> | undefined)[]
  readonly reads: string[]
  readonly asked: string[]
}

/**
 * A journaled project: the sidecar and journal.py exist, journal.py answers `status` and
 * `position` from `given` over EXAMPLE_JOURNAL, git answers the branch, and the example
 * artifacts read as the fixtures. Every process run, read and existence check that reaches
 * the world is recorded (a hook registered above it may answer first).
 */
export function journaledWorld(on: On, given: Partial<JournalWorld> = {}): JournalRecord {
  const journal: JournalWorld = { ...EXAMPLE_JOURNAL, ...given }
  const record: JournalRecord = { runs: [], cwds: [], envs: [], reads: [], asked: [] }
  const { runs, cwds, envs, reads, asked } = record
  const isSidecar = (path: string): boolean =>
    journal.sidecarDir === null ? path.endsWith('/.claude/shipgate.json') : path === `${journal.sidecarDir}/.claude/shipgate.json`
  on('fs.exists', async (_$, e) => {
    asked.push(e.path)
    return { value: isSidecar(e.path) || e.path.endsWith('/shipgate/scripts/journal.py') }
  })
  on('fs.read', async (_$, e) => {
    reads.push(e.path)
    if (e.path.endsWith('.claude/shipgate.json')) return { value: JSON.stringify(journal.sidecar()) }
    if (e.path.endsWith('example.worklog.md')) return { value: journal.worklog }
    if (e.path.endsWith('0007-example-decision.md')) return { value: ADR }
    if (e.path.endsWith('/docs/prd/example.md')) return { value: PRD }
    return { deny: `no such fixture: ${e.path}` }
  })
  on('process.run', async (_$, e) => {
    const argv = [...e.argv]
    runs.push(argv)
    cwds.push(e.init?.cwd)
    envs.push(e.init?.env === undefined ? undefined : { ...e.init.env })
    if (argv[0] === 'git') return ok(`${journal.branch(argv[1] === '-C' ? (argv[2] ?? null) : null)}\n`)
    if (argv.includes('status')) return ok(JSON.stringify(journal.status(argv)))
    if (argv.includes('position')) {
      const doc = journal.position(argv[argv.indexOf('--stream') + 1] ?? '')
      return doc === null ? { value: exited(1, 'error: no such stream') } : ok(JSON.stringify(doc))
    }
    return ok('')
  })
  return record
}

/** How a journal.py run fails above the world: a whole process result, or the engine's rejection with this text. */
export type RunFault = { readonly kind: 'exits'; readonly ran: ProcessRunResult } | { readonly kind: 'rejects'; readonly text: string }

/**
 * journal.py runs answered by `fault` first, registered above the world (so call it before
 * `journaledWorld`): a fault for the argv, or null to pass the run on to the world. The runs
 * it answered are recorded (`faulted`); the world records only those it answers itself.
 */
export function journalFaults(on: On, fault: (argv: readonly string[]) => RunFault | null): { faulted: string[][] } {
  const faulted: string[][] = []
  on('process.run', { argv: ['python3'] }, async (_$, e, next) => {
    const found = fault(e.argv)
    if (found === null) return next(e)
    faulted.push([...e.argv])
    return found.kind === 'exits' ? { value: found.ran } : { deny: found.text }
  })
  return { faulted }
}

/** A run that exits with `ran`. */
export const exits = (ran: ProcessRunResult): RunFault => ({ kind: 'exits', ran })

/** A run the engine rejects with `text` (the person's cut: CUT_RUN). */
export const rejects = (text: string): RunFault => ({ kind: 'rejects', text })
