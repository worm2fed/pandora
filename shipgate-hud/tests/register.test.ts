import { describe, expect, mock, test } from 'claude-code/testing'
import type { Engine } from 'claude-code/testing'
import type { CommandRunInput, On, PromptSubmitInput, RenderSurface, SessionUsage } from 'claude-code'

import { AUTHORIZED, EXAMPLE_FEATURE, EXAMPLE_POSITION, EXAMPLE_STREAM, SIDECAR, featureOf, olderStatus } from './fixtures'
import type { FeatureJson, PositionJson } from './fixtures'
import { POSITION_GOLDEN, STATUS_GOLDEN } from './fixtures.journal'
import { SIDECAR_CASES } from './fixtures.sidecar'
import {
  BAND,
  CUT_RUN,
  PANE,
  SESSION_ID,
  START,
  bareWorld,
  engineWorld,
  exited,
  exits,
  flagValues,
  journalFaults,
  journaledWorld,
  measureOf,
  ok,
  printed,
  rejects,
  stateWorld,
  statusOver,
  usageError,
  usageOf,
  usageWorld,
  withHandoff,
} from './world'
import {
  REVIEW_LAUNCH_RESULT,
  REVIEW_NOTIFICATION,
  REVIEW_NOTIFICATION_TRUNCATED,
  REVIEW_OUTPUT_FILE,
  REVIEW_OUTPUT_PATH,
  REVIEW_RETURN,
  REVIEW_RETURN_ABORTED,
  must,
  notificationOf,
} from './fixtures.review'
import { listOf, recordOf } from '../hooks/json'
import { MIN_SHIPGATE_VERSION, isoTime, streamName } from '../hooks/journal'
import { clock as localClock } from '../hooks/position'
import { decodeReviewReturn, decodeReviewState, decodeStoredBoards, encodeStoredBoards, findingPrompt, roundId, toReviewBoard } from '../hooks/review'
import type { ReviewState } from '../types'

/** `/hud` typed by the person. */
const HUD_COMMAND: CommandRunInput = { command: 'hud', args: '', origin: { kind: 'composer' }, presentation: { isFullscreen: false, columns: 100 } }

/** The orchestrator appends to the journal: a Bash call the HUD refreshes after. */
const APPEND = 'python3 shipgate/scripts/journal.py append --stream s --type deviation --data "{}"'

/** journal.py's `status` runs among the recorded runs. */
const statusRuns = (runs: readonly string[][]): string[][] => runs.filter(argv => argv[0] === 'python3' && argv.includes('status'))

/** journal.py's `position` runs among the recorded runs. */
const positionRuns = (runs: readonly string[][]): string[][] => runs.filter(argv => argv[0] === 'python3' && argv.includes('position'))

/** The stream a `position` run asked for. */
const streamAsked = (argv: readonly string[]): string | undefined => argv[argv.indexOf('--stream') + 1]

/** The git runs into a directory (`git -C <dir>`), by directory. */
const gitDirs = (runs: readonly string[][]): (string | undefined)[] => runs.filter(argv => argv[0] === 'git' && argv[1] === '-C').map(argv => argv[2])

/** A directory entry, as `fs.list` answers it. */
const dir = (name: string) => ({ name, kind: 'dir' as const, size: 0, mtimeMs: 0, isLink: false })

/** The text the pane shows for the example stream's plan: T001 done, T002 failing, T003 ticked and unrecorded, T004 open. */
const EXAMPLE_PLAN = '1/4 done · 1 unrecorded · 1 failing'

/** The example sidecar at version 2 with `"db": null`: a project that declares no journal (shipgate ADR 0028, J2). */
const NO_JOURNAL_SIDECAR = { ...SIDECAR, version: 2, db: null }

/** The sidecar in the session's project root (START's). */
const ROOT_SIDECAR = `${START.cwd}/.claude/shipgate.json`

/** journal.py's runs among the recorded runs, whatever the subcommand. */
const journalRuns = (runs: readonly string[][]): string[][] => runs.filter(argv => argv[0] === 'python3')

/** Does the pane show the Off view (no journal found)? */
const isOffShown = async ($: Engine): Promise<boolean> => {
  const pane = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
  const off = (await pane.find({ type: 'Text', text: 'No shipgate journal found in this project.' })) !== undefined
  await pane.unmount()
  return off
}

/** A world's own Bash tool, so a journal append can run and refresh the position. */
const appendWorld = (on: On): void => {
  on('tool.call', { tool: 'Bash' }, async () => ({ result: { stdout: 'appended', stderr: '' } }))
}

/** The orchestrator appends to the journal: the HUD refreshes, and the shown stream may move. */
const refreshByAppend = ($: Engine, id = 'append-1') => $.tool.call({ tool: 'Bash', tool_use_id: id, command: APPEND })

/** The hooks environment has no DOM lib: the runtime timer, reached through globalThis. */
const sleep = (ms: number): Promise<void> =>
  new Promise<void>(resolve => {
    // cast: the test runtime has setTimeout; the hooks' lib (es2023, no DOM) does not declare it
    const timer = globalThis as unknown as { setTimeout: (fn: () => void, ms: number) => void }
    timer.setTimeout(resolve, ms)
  })

/**
 * A checkout of repos under `root` (root-relative path → the branch git prints there, `HEAD`
 * when detached), and nothing else: a directory lists the next segments of the repo paths
 * under it, and `.git` exists in each repo. Register it before `journaledWorld`; pass its
 * `branch` to it (absolute directories, the gate's, are read relative to `root` too).
 */
const checkoutWorld = (on: On, root: string, repos: Readonly<Record<string, string>>, own = 'main'): { branch: (dir: string | null) => string; asked: string[] } => {
  const asked: string[] = []
  const relative = (path: string): string | null => (path === root ? '' : path.startsWith(`${root}/`) ? path.slice(root.length + 1) : null)
  const children = (at: string): string[] => [
    ...new Set(
      Object.keys(repos)
        .filter(path => at === '' || path.startsWith(`${at}/`))
        .map(path => (at === '' ? path : path.slice(at.length + 1)).split('/')[0] ?? '')
        .filter(name => name !== ''),
    ),
  ]
  on('fs.exists', { path: /\/\.git$/ }, async (_$, e) => {
    asked.push(e.path)
    const repo = relative(e.path.slice(0, -'/.git'.length))
    return { value: repo !== null && repo in repos }
  })
  on('fs.list', async (_$, e) => {
    const at = relative(e.path ?? root)
    const names = at === null ? [] : children(at)
    return names.length === 0 ? { deny: `no such directory: ${e.path ?? root}` } : { value: names.map(dir) }
  })
  return {
    asked,
    branch: path => {
      const at = path === null ? '' : (relative(path) ?? path)
      return at === '' ? own : (repos[at] ?? '')
    },
  }
}

describe('register', () => {
  test('without the sidecar: no process runs, no pane, the band passes through, /hud explains', async ($, on) => {
    const { commands, opened } = engineWorld(on)
    const { runs } = bareWorld(on)
    await $.session.start(START)
    expect(commands).toEqual(['hud'])
    expect(runs).toEqual([])
    expect(opened).toEqual([])
    const band = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...BAND })
    expect(await band.find({ key: 'open-hud' })).toBeUndefined()
    await band.unmount()
    const answer = await $.command.run(HUD_COMMAND)
    expect(JSON.stringify(answer)).toContain('/shipgate:setup')
  })

  test('with the sidecar: session.start runs status once and position once, opens the pane, draws the stream', async ($, on) => {
    const { opened } = engineWorld(on)
    const { runs, reads } = journaledWorld(on)
    await $.session.start(START)
    expect(statusRuns(runs).map(argv => argv.slice(2))).toEqual([['status', '--json', `--session=${SESSION_ID}`, `--branch=${EXAMPLE_STREAM}`]])
    expect(positionRuns(runs).map(streamAsked)).toEqual([EXAMPLE_STREAM])
    // the artifacts the position names were read under the project root, and nothing the journal did not name
    expect(reads.filter(path => !path.endsWith('.claude/shipgate.json'))).toEqual([
      `${START.cwd}/docs/prd/example.worklog.md`,
      `${START.cwd}/docs/adr/0007-example-decision.md`,
      `${START.cwd}/docs/prd/example.md`,
    ])
    expect(opened).toEqual(['shipgate-hud'])
    const band = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...BAND })
    expect((await band.find({ type: 'Text', text: /feat\/example-stream/ }))?.text).toContain('implement')
    await band.unmount()
    const pane = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
    expect(await pane.find({ type: 'Text', text: EXAMPLE_PLAN })).toBeDefined()
    await pane.unmount()
  })

  // SC-005: the trace comes from position (HUD ADR 0007, amended): a bound refresh runs no `log`
  test('a bound refresh runs status and position only: no log run', async ($, on) => {
    engineWorld(on)
    const { runs } = journaledWorld(on)
    appendWorld(on)
    await $.session.start(START)
    await refreshByAppend($)
    const journalRuns = runs.filter(argv => argv[0] === 'python3').map(argv => argv[2])
    expect(journalRuns).toEqual(['status', 'position', 'status', 'position'])
    expect(runs.some(argv => argv.includes('log'))).toBe(false)
  })

  test('position\'s trace reaches the pane: a skipped signals block in Flow, the verdict\'s ranking in Review', async ($, on) => {
    engineWorld(on)
    journaledWorld(on, { position: stream => ({ ...POSITION_GOLDEN.signals, stream }) })
    await $.session.start(START)
    const pane = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
    await pane.press({ key: 'tab-flow' })
    expect(await pane.find({ type: 'Text', text: /^route-and-map: no risk signals recorded · signals-missing deviation seq \d+$/ })).toBeDefined()
    await pane.press({ key: 'tab-review' })
    expect(await pane.find({ type: 'Text', text: /^READ FIRST · graph · seq \d+ · fix · churn · fan-in$/ })).toBeDefined()
    expect(await pane.find({ type: 'Text', text: '1. src/golden.py  top · high · top' })).toBeDefined()
    await pane.unmount()
  })

  test('a position whose trace has another shape is a BadShape the pane shows, never an empty trace', async ($, on) => {
    engineWorld(on)
    journaledWorld(on, { position: stream => ({ ...EXAMPLE_POSITION, stream, trace: { ...EXAMPLE_POSITION.trace, signals_missing: [{ seq: 1, at: 'yesterday' }] } }) })
    await $.session.start(START)
    const pane = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
    expect(await pane.find({ type: 'Text', text: /\$\.trace\.signals_missing\[0\]\.at/ })).toBeDefined()
    await pane.unmount()
  })

  test('a Bash call that appends to the journal triggers a refresh; another Bash call does not', async ($, on) => {
    engineWorld(on)
    const { runs } = journaledWorld(on)
    appendWorld(on)
    await $.session.start(START)
    const before = statusRuns(runs).length
    await $.tool.call({ tool: 'Bash', tool_use_id: 't1', command: 'ls -la' })
    expect(statusRuns(runs).length).toBe(before)
    await refreshByAppend($, 't2')
    expect(statusRuns(runs).length).toBe(before + 1)
  })

  test('position --stream gets the stream the brief names, not the branch', async ($, on) => {
    engineWorld(on)
    // journal.py names a `feature/`-prefixed stream for the branch: the HUD asks for that stream
    const { runs } = journaledWorld(on, {
      status: argv => ({ ...statusOver([featureOf('feature/example-stream')])(argv), branch_match: 'feature/example-stream' }),
    })
    await $.session.start(START)
    expect(positionRuns(runs).map(streamAsked)).toEqual(['feature/example-stream'])
  })

  test('no stream matches the branch: the pane says this session drives none, no band, no position run', async ($, on) => {
    engineWorld(on)
    const { runs } = journaledWorld(on, { status: statusOver([featureOf('feature/other-stream')]) })
    await $.session.start(START)
    expect(positionRuns(runs)).toEqual([])
    const pane = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
    expect(await pane.find({ type: 'Text', text: 'This session drives no stream.' })).toBeDefined()
    expect(await pane.find({ type: 'Text', text: 'No live stream nearby.' })).toBeDefined()
    await pane.unmount()
    const band = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...BAND })
    expect(await band.find({ key: 'open-hud' })).toBeUndefined()
    await band.unmount()
  })

  // A session drives the stream it writes to, which need not be the checkout's: an epic's
  // planning stream has no branch, and parallel sessions on one project drive different streams.
  test('the stream this session drives wins over the checked-out branch, in one status call', async ($, on) => {
    engineWorld(on)
    const { runs } = journaledWorld(on, { status: statusOver([featureOf('epic-example'), EXAMPLE_FEATURE], { [SESSION_ID]: 'epic-example' }) })
    await $.session.start(START)
    expect(statusRuns(runs).length).toBe(1)
    expect(statusRuns(runs)[0]).toContain(`--session=${SESSION_ID}`)
    expect(statusRuns(runs)[0]).toContain(`--branch=${EXAMPLE_STREAM}`)
    expect(positionRuns(runs).map(streamAsked)).toEqual(['epic-example'])
    const band = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...BAND })
    expect(await band.find({ type: 'Text', text: /epic-example/ })).toBeDefined()
    expect(await band.find({ type: 'Text', text: /feat\/example-stream/ })).toBeUndefined()
    await band.unmount()
  })

  for (const [session, stream] of [['session-a', 'epic-example'], ['session-b', 'feat/other-stream']] as const) {
    test(`parallel sessions on one checkout: ${session} sees the stream it drives`, async ($, on) => {
      engineWorld(on, { sessionId: session })
      // one journal, two sessions writing to different streams; status answers per --session
      const features = [featureOf('epic-example'), featureOf('feat/other-stream'), EXAMPLE_FEATURE]
      const { runs } = journaledWorld(on, { status: statusOver(features, { 'session-a': 'epic-example', 'session-b': 'feat/other-stream' }) })
      await $.session.start(START)
      expect(positionRuns(runs).map(streamAsked)).toEqual([stream])
      const band = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...BAND })
      expect(await band.find({ type: 'Text', text: new RegExp(stream.replace('/', '\\/')) })).toBeDefined()
      await band.unmount()
    })
  }

  // shipgate 0.19.0 (its ADR 0010): a session whose only write is the user's own decision
  // (`--actor user`) binds through the row's `recorded_by`. journal.py computes that binding,
  // and test_hud_contract.py proves it; here the HUD draws journal.py's golden answer for that
  // session, asked with that session's id, and binds the stream it names.
  test('the stream journal.py names for a session whose only write is a user row is bound', async ($, on) => {
    const USER_SESSION = 'session-golden-user'
    const USER_STREAM = 'feature/golden-user'
    engineWorld(on, { sessionId: USER_SESSION })
    const { runs } = journaledWorld(on, {
      // journal.py's answers per --session: this session's, else one that names no session
      status: argv => (flagValues(argv, 'session').includes(USER_SESSION) ? STATUS_GOLDEN.session_user : STATUS_GOLDEN.all),
      position: stream => (stream === USER_STREAM ? POSITION_GOLDEN.user : null),
    })
    await $.session.start(START)
    expect(statusRuns(runs).length).toBe(1)
    expect(statusRuns(runs)[0]).toContain(`--session=${USER_SESSION}`)
    expect(positionRuns(runs).map(streamAsked)).toEqual([USER_STREAM])
    const band = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...BAND })
    expect(await band.find({ type: 'Text', text: /feature\/golden-user/ })).toBeDefined()
    await band.unmount()
    const pane = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
    expect(await pane.find({ type: 'Text', text: /drives no stream/ })).toBeUndefined()
    await pane.unmount()
  })

  test('a status call that fails for another reason shows the error, not a fallback', async ($, on) => {
    engineWorld(on)
    const { faulted } = journalFaults(on, argv => (argv.includes('status') ? exits(exited(1, 'journal database not found')) : null))
    const { runs } = journaledWorld(on)
    await $.session.start(START)
    expect(statusRuns(faulted).length).toBe(1)
    expect(runs.filter(argv => argv[0] === 'python3')).toEqual([])
    const pane = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
    expect(await pane.find({ type: 'Text', text: /journal database not found/ })).toBeDefined()
    await pane.unmount()
  })

  // D1: python3 exits 2 for a script file it cannot open, as argparse does for an unknown flag;
  // only argparse's usage text makes an exit 2 a version mismatch.
  test('D1: an exit 2 without argparse\'s usage text is a failed run, not an older journal.py', async ($, on) => {
    engineWorld(on)
    journalFaults(on, () => exits(exited(2, "python3: can't open file '/x/shipgate/scripts/journal.py': [Errno 2] No such file or directory\n")))
    journaledWorld(on)
    await $.session.start(START)
    const pane = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
    expect(await pane.find({ type: 'Text', text: /journal\.py exited 2: python3: can't open file/ })).toBeDefined()
    expect(await pane.find({ type: 'Text', text: /shipgate is older than/ })).toBeUndefined()
    await pane.unmount()
  })

  test('journal.py moved by a plugin update: a run that exits with the script gone searches again and runs the new one', async ($, on) => {
    engineWorld(on)
    mock.env(on, { CLAUDE_CONFIG_DIR: '/cfg' })
    const NEW = '/cfg/plugins/cache/market/shipgate/0.18.0/scripts/journal.py'
    let isMoved = false
    on('fs.exists', { path: /journal\.py$/ }, async (_$, e) => ({ value: isMoved ? e.path === NEW : !e.path.startsWith('/cfg/') }))
    on('fs.list', async (_$, e) => {
      if (e.path === '/cfg/plugins/cache') return { value: [dir('market')] }
      if (e.path === '/cfg/plugins/cache/market/shipgate') return { value: [dir('0.18.0')] }
      return { deny: 'no such directory' }
    })
    const { faulted } = journalFaults(on, argv => (isMoved && argv[1] !== NEW ? exits(exited(2, `python3: can't open file '${argv[1] ?? ''}': [Errno 2] No such file or directory`)) : null))
    const { runs } = journaledWorld(on)
    appendWorld(on)
    await $.session.start(START)
    const before = statusRuns(runs)[0]?.[1]
    expect(before).toMatch(/shipgate-hud\/\.\.\/shipgate\/scripts\/journal\.py$/)
    isMoved = true
    await refreshByAppend($)
    // the old path exited (python3 could not open it); the search found the new one, and the refresh ran it
    expect(statusRuns(faulted).map(argv => argv[1])).toEqual([before])
    expect(statusRuns(runs).map(argv => argv[1])).toEqual([before, NEW])
    const band = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...BAND })
    expect(await band.find({ type: 'Text', text: /feat\/example-stream/ })).toBeDefined()
    await band.unmount()
  })

  test('a shell cd into a nested repo does not move the HUD: sidecar, journal, branch and writes stay anchored on the session root', async ($, on) => {
    const { opened } = engineWorld(on, { shell: `${START.cwd}/source/svc` }) // the shell stepped into a nested repo
    on('tool.call', { tool: ['Write', 'Edit'] }, async () => ({ result: { filePath: 'x', content: '' } }))
    // the root is an umbrella on a branch with no stream; the nested repo carries it
    const checkout = checkoutWorld(on, START.cwd, { 'svc-a': EXAMPLE_STREAM })
    const { runs, cwds, asked } = journaledWorld(on, { branch: checkout.branch })
    await $.session.start(START)
    expect(opened).toEqual(['shipgate-hud'])
    // the sidecar was looked for from the root, never from the shell's directory
    expect(asked.filter(p => p.endsWith('/.claude/shipgate.json'))).toEqual([`${START.cwd}/.claude/shipgate.json`])
    // the nested repo was found by an absolute check under the root, and probed from the root
    expect(checkout.asked).toContain(`${START.cwd}/svc-a/.git`)
    expect(gitDirs(runs)).toEqual(['svc-a'])
    // every git and journal.py run happened in the root
    expect(cwds.every(cwd => cwd === START.cwd)).toBe(true)
    // the root's branch named nothing; the one nested branch named one live stream
    expect(statusRuns(runs).map(argv => argv.slice(2))).toEqual([
      ['status', '--json', `--session=${SESSION_ID}`, '--branch=main'],
      ['status', '--json', `--nested-branch=${EXAMPLE_STREAM}`],
    ])
    // a relative write path resolves where the tool resolves it (the shell's directory) and is matched against the root
    const refreshes = () => positionRuns(runs).length
    const before = refreshes()
    await $.tool.call({ tool: 'Write', tool_use_id: 'w-cd', file_path: '../../plugin/docs/prd/example-stream.worklog.md', content: '' })
    expect(refreshes()).toBe(before + 1)
  })

  test('a session inside a nested repo of an umbrella: the sidecar above is found, the journal runs there, artifacts read from there', async ($, on) => {
    const nested = `${START.cwd}/source/svc`
    engineWorld(on, { root: nested })
    on('tool.call', { tool: ['Write', 'Edit'] }, async () => ({ result: { filePath: 'x', content: '' } }))
    const { runs, cwds, reads, asked } = journaledWorld(on, { sidecarDir: START.cwd })
    const ran = (): { argv: string[]; cwd: string | undefined }[] => runs.map((argv, index) => ({ argv, cwd: cwds[index] }))
    await $.session.start({ ...START, cwd: nested })
    // the sidecar was looked for in the session directory first, then upward
    expect(asked.filter(p => p.endsWith('/.claude/shipgate.json'))).toEqual([`${nested}/.claude/shipgate.json`, `${START.cwd}/source/.claude/shipgate.json`, `${START.cwd}/.claude/shipgate.json`])
    // journal.py ran in the project root, git in the session root (here the nested repo)
    // status, then position: every journal run in the umbrella root
    expect(ran().filter(r => r.argv[0] === 'python3').map(r => r.cwd)).toEqual([START.cwd, START.cwd])
    expect(ran().find(r => r.argv[0] === 'git')?.cwd).toBe(nested)
    // every artifact was read under the project root, none under the nested repo
    expect(reads.every(p => p.startsWith(`${START.cwd}/`) && !p.startsWith(`${nested}/`))).toBe(true)
    const pane = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
    expect(await pane.find({ type: 'Text', text: EXAMPLE_PLAN })).toBeDefined()
    await pane.unmount()
    // a write into the umbrella's artifact home triggers a refresh; one into the nested repo's own tree does not
    const before = statusRuns(runs).length
    await $.tool.call({ tool: 'Write', tool_use_id: 'w-nested-1', file_path: 'src/app.ts', content: '' })
    expect(statusRuns(runs).length).toBe(before)
    await $.tool.call({ tool: 'Write', tool_use_id: 'w-nested-2', file_path: `${START.cwd}/plugin/docs/prd/example.worklog.md`, content: '' })
    expect(statusRuns(runs).length).toBe(before + 1)
    // a write given relative to the nested session dir with ../ reaches the umbrella's artifact home
    await $.tool.call({ tool: 'Write', tool_use_id: 'w-up', file_path: '../../plugin/docs/prd/example-stream.worklog.md', content: '' })
    expect(statusRuns(runs).length).toBe(before + 2)
  })

  test('a worklog the journal found by its name is read and drawn as found by its name', async ($, on) => {
    engineWorld(on)
    journaledWorld(on, { position: stream => ({ ...EXAMPLE_POSITION, stream, artifacts: { ...EXAMPLE_POSITION.artifacts, worklog_from: 'name' } }) })
    await $.session.start(START)
    const pane = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
    expect(await pane.find({ type: 'Text', text: EXAMPLE_PLAN })).toBeDefined()
    expect(await pane.find({ type: 'Text', text: 'docs/prd/example.worklog.md · found by its name' })).toBeDefined()
    await pane.unmount()
  })

  test('an umbrella: the session directory is no git repo, one live stream among the nested branches binds, a dormant one does not count', async ($, on) => {
    engineWorld(on)
    // a repo, one beside it on a dormant stream, a worktree inside the first and one beside the
    // repos (each on a branch of no stream); no `source/` or `packages/`
    const checkout = checkoutWorld(on, START.cwd, {
      older: 'feat/older-stream',
      service: EXAMPLE_STREAM,
      'service/.worktrees/wt-inside': 'feat/wt-inside',
      '.worktrees/wt-beside': 'feat/wt-beside',
    })
    const dormant: FeatureJson = { ...featureOf('feat/older-stream'), lifecycle: 'dormant', last_event: { ts: '2026-09-01T09:30:00+00:00' } }
    const { runs } = journaledWorld(on, { status: statusOver([EXAMPLE_FEATURE, dormant]), branch: path => (path === null ? 'HEAD' : checkout.branch(path)) })
    await $.session.start(START)
    // every nested repo's branch was asked for — a repo, its worktrees, then the parent's
    expect(gitDirs(runs)).toEqual(['older', 'service', 'service/.worktrees/wt-inside', '.worktrees/wt-beside'])
    // the session is asked first (the root has no branch), then every nested branch in one call
    expect(statusRuns(runs).map(argv => argv.slice(2))).toEqual([
      ['status', '--json', `--session=${SESSION_ID}`],
      ['status', '--json', '--nested-branch=feat/older-stream', `--nested-branch=${EXAMPLE_STREAM}`, '--nested-branch=feat/wt-inside', '--nested-branch=feat/wt-beside'],
    ])
    expect(positionRuns(runs).map(streamAsked)).toEqual([EXAMPLE_STREAM])
    const band = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...BAND })
    expect((await band.find({ type: 'Text', text: /feat\/example-stream/ }))?.text).toContain('implement')
    await band.unmount()
  })

  // The repros of problems 1 and 2, inverted: a session at an umbrella root that wrote to no
  // stream. The umbrella root is a repo on `main` (no stream). Four nested checkouts sit on
  // branches with live streams. An issue worktree of the umbrella (`.worktrees/<name>`,
  // detached) holds a fifth repo on the newest stream.
  describe('repro: an umbrella session that drives no stream', () => {
    const STREAMS: Readonly<Record<string, string>> = {
      'feat/stream-a': '2026-10-01T15:27:00+00:00',
      'feat/stream-b': '2026-10-01T13:36:00+00:00',
      'feat/stream-c': '2026-10-01T12:32:00+00:00',
      'feat/stream-d': '2026-10-01T11:37:00+00:00',
      'feat/stream-e': '2026-10-01T22:10:00+00:00', // the newest, in the issue worktree only
    }
    // the branch each checkout answers `git -C <dir> rev-parse` with; HEAD is a detached checkout
    const REPOS: Readonly<Record<string, string>> = {
      '.worktrees/issue-e': 'HEAD',
      '.worktrees/issue-e/source/svc-a': 'feat/stream-e',
      'source/svc-a': 'feat/stream-a',
      'source/svc-b': 'main',
      'source/svc-b/.worktrees/b-wt': 'feat/stream-b',
      'source/svc-c': 'feat/stream-c',
      'source/svc-d': 'feat/stream-d',
    }

    /** The live streams as journal.py lists them, read on every status run (so a test can move one); `authorized` publish. */
    const featuresOf = (streams: Readonly<Record<string, string>>, authorized: readonly string[] = []): FeatureJson[] =>
      Object.entries(streams).map(([stream, ts]) => ({ ...featureOf(stream, authorized.includes(stream) ? AUTHORIZED : { kind: 'held' }), last_event: { ts } }))

    /** The umbrella world; `streams` is read on every status run, so a test can move a stream. */
    const umbrellaWorld = (on: On, streams: Record<string, string>, authorized: readonly string[] = [], root = START.cwd) => {
      const checkout = checkoutWorld(on, root, root === START.cwd ? REPOS : { 'source/svc-a': 'feat/stream-e' }, root === START.cwd ? 'main' : 'HEAD')
      return journaledWorld(on, {
        // journal.py marks no stream for this session: it wrote to none
        status: argv => statusOver(featuresOf(streams, authorized))(argv),
        position: stream => ({ ...EXAMPLE_POSITION, stream, publish: authorized.includes(stream) ? AUTHORIZED : { kind: 'held' } }),
        branch: checkout.branch,
      })
    }

    test('problem 1: the session binds nothing, the pane names the nearby live streams, and a moving stream changes nothing', async ($, on) => {
      engineWorld(on)
      const streams = { ...STREAMS }
      const { runs } = umbrellaWorld(on, streams)
      appendWorld(on)
      await $.session.start(START)
      // the session call came first, with the root's own branch, and marked nothing; then one call with every nested branch
      expect(statusRuns(runs).map(argv => argv.slice(2))).toEqual([
        ['status', '--json', `--session=${SESSION_ID}`, '--branch=main'],
        ['status', '--json', '--nested-branch=feat/stream-a', '--nested-branch=feat/stream-b', '--nested-branch=feat/stream-c', '--nested-branch=feat/stream-d'],
      ])
      // the issue worktree is detached and is not walked below: its repo is not this session's
      expect(gitDirs(runs)).toContain('.worktrees/issue-e')
      expect(gitDirs(runs)).not.toContain('.worktrees/issue-e/source/svc-a')
      // four live matches bind nothing: no position, no band
      expect(positionRuns(runs)).toEqual([])
      const band = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...BAND })
      expect(await band.find({ key: 'open-hud' })).toBeUndefined()
      await band.unmount()
      const pane = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
      expect(await pane.find({ type: 'Text', text: 'This session drives no stream.' })).toBeDefined()
      expect(await pane.find({ type: 'Text', text: '4 live streams nearby, named by this checkout:' })).toBeDefined()
      for (const stream of ['feat/stream-a', 'feat/stream-b', 'feat/stream-c', 'feat/stream-d']) expect(await pane.find({ type: 'Text', text: `  ${stream}` })).toBeDefined()
      expect(await pane.find({ type: 'Text', text: /feat\/stream-e/ })).toBeUndefined()
      await pane.unmount()
      // another session moves stream B; the next refresh still binds nothing
      streams['feat/stream-b'] = '2026-10-01T15:40:00+00:00'
      await refreshByAppend($, 'other-moved')
      expect(positionRuns(runs)).toEqual([])
      const after = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...BAND })
      expect(await after.find({ key: 'open-hud' })).toBeUndefined()
      await after.unmount()
      const again = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
      expect(await again.find({ type: 'Text', text: 'This session drives no stream.' })).toBeDefined()
      await again.unmount()
    })

    const gateWorld = (on: On, answer = 'Refuse'): { asked: string[] } => {
      const asked: string[] = []
      on('tool.check', { tool: 'Bash' }, async () => ({ decision: 'allow' as const, reason: 'beneath' }))
      on('tool.call', { tool: 'AskUserQuestion' }, async (_$, e) => {
        const question = String(listOf(recordOf(e)?.['questions'])?.map(recordOf)[0]?.['question'] ?? '')
        asked.push(question)
        return { result: { answers: { [question]: answer } } }
      })
      return { asked }
    }

    test('problem 2: a push from a nested repo is held against the stream of the branch it publishes', async ($, on) => {
      engineWorld(on)
      const { runs } = umbrellaWorld(on, { ...STREAMS })
      const { asked } = gateWorld(on)
      await $.session.start(START)
      const verdict = await $.tool.check({ tool: 'Bash', input: { command: 'git -C source/svc-d push' } })
      // the HEAD of the directory the command runs in, resolved against the shell's directory
      expect(gitDirs(runs).at(-1)).toBe(`${START.cwd}/source/svc-d`)
      expect(statusRuns(runs).at(-1)?.slice(2)).toEqual(['status', '--json', '--branch=feat/stream-d'])
      expect(asked.length).toBe(1)
      expect(asked[0]).toContain('feat/stream-d')
      expect(asked[0]).not.toContain('feat/stream-a')
      expect(verdict.decision).toBe('deny')
      expect(verdict.reason).toContain('feat/stream-d')
    })

    test('problem 2: a push from a nested repo whose stream is authorized passes, whatever the other streams say', async ($, on) => {
      engineWorld(on)
      umbrellaWorld(on, { ...STREAMS }, ['feat/stream-d'])
      const { asked } = gateWorld(on)
      await $.session.start(START)
      expect(await $.tool.check({ tool: 'Bash', input: { command: 'cd source/svc-d && git push' } })).toMatchObject({ decision: 'allow', reason: 'beneath' })
      expect(asked).toEqual([])
    })

    test('an issue-worktree session: its nested repos sit on one branch, so it binds that stream before its first write', async ($, on) => {
      const root = `${START.cwd}/.worktrees/issue-e`
      engineWorld(on, { root })
      const { runs } = umbrellaWorld(on, { ...STREAMS }, [], root)
      await $.session.start({ ...START, cwd: root })
      // the worktree is detached (no --branch); its one nested branch names one live stream
      expect(statusRuns(runs).map(argv => argv.slice(2))).toEqual([
        ['status', '--json', `--session=${SESSION_ID}`],
        ['status', '--json', '--nested-branch=feat/stream-e'],
      ])
      expect(positionRuns(runs).map(streamAsked)).toEqual(['feat/stream-e'])
      const band = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...BAND })
      expect(await band.find({ type: 'Text', text: /feat\/stream-e/ })).toBeDefined()
      await band.unmount()
    })

    // D1: a failed nested probe was skipped, and the session read as driving no stream; the gate then passed.
    test('D1: a nested status call that fails is a failed refresh, not an unbound session, and the gate holds', async ($, on) => {
      engineWorld(on)
      journalFaults(on, argv => (flagValues(argv, 'nested-branch').length > 0 ? exits(exited(1, 'sqlite3.OperationalError: database is locked')) : null))
      umbrellaWorld(on, { ...STREAMS })
      const { asked } = gateWorld(on)
      await $.session.start(START)
      const pane = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
      expect(await pane.find({ type: 'Text', text: /refresh failed — journal\.py exited 1: sqlite3\.OperationalError: database is locked/ })).toBeDefined()
      expect(await pane.find({ type: 'Text', text: 'This session drives no stream.' })).toBeUndefined()
      await pane.unmount()
      // the push publishes `main`, which has no stream: the bound stream decides, and it could not be read
      const verdict = await $.tool.check({ tool: 'Bash', input: { command: 'git push' } })
      expect(asked.length).toBe(1)
      expect(asked[0]).toContain('database is locked')
      expect(verdict.decision).toBe('deny')
    })
  })

  test('a Write into a configured artifact home triggers a refresh; one elsewhere does not', async ($, on) => {
    engineWorld(on)
    const { runs } = journaledWorld(on)
    on('tool.call', { tool: ['Write', 'Edit'] }, async () => ({ result: { filePath: 'x', content: '' } }))
    await $.session.start(START)
    const count = () => statusRuns(runs).length
    const before = count()
    await $.tool.call({ tool: 'Write', tool_use_id: 'w1', file_path: 'src/app.ts', content: '' })
    expect(count()).toBe(before)
    // the sidecar's homes are `*/docs/prd/*.md`, merged over shipgate's defaults: a plugin-scoped PRD matches …
    await $.tool.call({ tool: 'Write', tool_use_id: 'w2', file_path: 'plugin/docs/prd/example.worklog.md', content: '' })
    expect(count()).toBe(before + 1)
    // … an absolute path is made relative to the session directory first …
    await $.tool.call({ tool: 'Write', tool_use_id: 'w3', file_path: `${START.cwd}/plugin/docs/adr/0002-x.md`, content: '' })
    expect(count()).toBe(before + 2)
    // … and a path outside the project never matches, however it ends
    await $.tool.call({ tool: 'Write', tool_use_id: 'w4', file_path: '/elsewhere/plugin/docs/prd/x.md', content: '' })
    expect(count()).toBe(before + 2)
  })

  // R1-F4: an absolute path that climbed above `/` normalized to `..`, never to a path under the project.
  test('R1-F4: a written absolute path that climbs above / stops at /, as POSIX does', async ($, on) => {
    engineWorld(on)
    const { runs } = journaledWorld(on)
    on('tool.call', { tool: ['Write', 'Edit'] }, async () => ({ result: { filePath: 'x', content: '' } }))
    await $.session.start(START)
    const before = statusRuns(runs).length
    await $.tool.call({ tool: 'Write', tool_use_id: 'w-root', file_path: `/../..${START.cwd}/plugin/docs/prd/example.md`, content: '' })
    expect(statusRuns(runs).length).toBe(before + 1)
  })

  test('a sidecar home whose class cannot be built is skipped: the homes after it still trigger, and the hook does not fail', async ($, on) => {
    engineWorld(on)
    // `[z-a]` is a range out of order: no RegExp can be built from it, nor from `[^z-a]`, whose
    // `^` is itself (R1-F6); `later` is a home after them
    const homes = { ...SIDECAR.artifact_homes, notes: 'notes/[z-a]*.md', caret: 'caret/[^z-a]*.md', later: 'later/*.md' }
    on('fs.read', { path: /\.claude\/shipgate\.json$/ }, async () => ({ value: JSON.stringify({ ...SIDECAR, artifact_homes: homes }) }))
    const { runs } = journaledWorld(on)
    on('tool.call', { tool: ['Write', 'Edit'] }, async () => ({ result: { filePath: 'x', content: 'written' } }))
    await $.session.start(START)
    const before = statusRuns(runs).length
    // a path only the bad home could name: the write lands, no refresh
    const written = await $.tool.call({ tool: 'Write', tool_use_id: 'w-bad', file_path: 'notes/b.md', content: '' })
    expect(written).toMatchObject({ result: { filePath: 'x', content: 'written' } })
    expect(statusRuns(runs).length).toBe(before)
    const caret = await $.tool.call({ tool: 'Write', tool_use_id: 'w-caret', file_path: 'caret/b.md', content: '' })
    expect(caret).toMatchObject({ result: { filePath: 'x', content: 'written' } })
    expect(statusRuns(runs).length).toBe(before)
    // a path in the home after it: the bad home is skipped, not thrown on, so this one is reached
    await $.tool.call({ tool: 'Write', tool_use_id: 'w-later', file_path: 'later/x.md', content: '' })
    expect(statusRuns(runs).length).toBe(before + 1)
  })

  test('refresh requests during a refresh coalesce into one trailing run', async ($, on) => {
    engineWorld(on)
    let release: () => void = () => {}
    const held = new Promise<void>(resolve => {
      release = resolve
    })
    let isHolding = false
    on('process.run', { argv: ['python3'] }, async (_$, e, next) => {
      if (isHolding && e.argv.includes('status')) {
        isHolding = false
        await held
      }
      return next(e)
    })
    const { runs } = journaledWorld(on)
    appendWorld(on)
    await $.session.start(START)
    const before = statusRuns(runs).length
    isHolding = true
    // three appends while the first refresh is held on its status run
    const calls = [refreshByAppend($, 'a1'), refreshByAppend($, 'a2'), refreshByAppend($, 'a3')]
    await sleep(20)
    release()
    await Promise.all(calls)
    // one run for the first request, one trailing run for the two that arrived meanwhile
    expect(statusRuns(runs).length).toBe(before + 2)
  })

  test('a resume in a session that never had a surface runs nothing', async ($, on) => {
    engineWorld(on, { surfaces: [] })
    on('classic.SessionStart', async () => ({}))
    const { runs } = journaledWorld(on)
    await $.session.start({ ...START, surface: null })
    await $.classic.SessionStart({ source: 'resume' })
    expect(runs).toEqual([])
  })

  test('a session with no surface runs nothing', async ($, on) => {
    engineWorld(on, { surfaces: [] })
    const { runs } = journaledWorld(on)
    await $.session.start({ ...START, surface: null })
    expect(runs).toEqual([])
  })

  test('after /clear the position is detected and refreshed again', async ($, on) => {
    engineWorld(on)
    on('classic.SessionStart', async () => ({}))
    const { runs } = journaledWorld(on)
    await $.session.start(START)
    const before = statusRuns(runs).length
    await $.classic.SessionStart({ source: 'clear' })
    expect(statusRuns(runs).length).toBe(before + 1)
  })

  // #8, SC-004: an org-managed session skips classic.* hooks for user mods; after /clear the
  // session id moves and $.state resets, and the next tick, tool call or prompt detects again
  describe('a session change with no classic.SessionStart (#8)', () => {
    const MOVED = 'session-b'

    /** A prompt the person typed in the composer. */
    const typed = (text: string): PromptSubmitInput => ({ text, origin: { kind: 'composer' }, wait: false })

    /** Is the example stream drawn in the band? */
    const isStreamShown = async ($: Engine): Promise<boolean> => {
      const band = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...BAND })
      const shown = (await band.find({ type: 'Text', text: /feat\/example-stream/ })) !== undefined
      await band.unmount()
      return shown
    }

    /**
     * A journaled session started as SESSION_ID, then moved to another id with $.state reset,
     * as /clear does: no classic.SessionStart is raised (each one that would reach the world is
     * recorded). The band draws nothing until the HUD detects again.
     */
    const clearedSession = async ($: Engine, on: On) => {
      const { moveSession, clock, prompts } = engineWorld(on)
      const { reset } = stateWorld(on)
      const classic: unknown[] = []
      on('classic.SessionStart', async (_$, e) => {
        classic.push(e)
        return {}
      })
      const record = journaledWorld(on)
      appendWorld(on)
      await $.session.start(START)
      expect(await isStreamShown($)).toBe(true)
      moveSession(MOVED)
      reset()
      expect(await isStreamShown($)).toBe(false)
      return { ...record, classic, clock, prompts, before: statusRuns(record.runs).length }
    }

    test('the next tool call detects again, off its path: the call returns first, then the stream draws; a second one runs nothing more', async ($, on) => {
      const { runs, classic, clock, before } = await clearedSession($, on)
      const result = await $.tool.call({ tool: 'Bash', tool_use_id: 'ls-1', command: 'ls' })
      // the call's own result came back, and no journal.py ran on its path
      expect(JSON.stringify(result)).toContain('appended')
      expect(statusRuns(runs).length).toBe(before)
      await clock.settle()
      expect(statusRuns(runs).length).toBe(before + 1)
      expect(await isStreamShown($)).toBe(true)
      expect(classic).toEqual([])
      // the same session id: no process, nothing more
      const ran = runs.length
      await $.tool.call({ tool: 'Bash', tool_use_id: 'ls-2', command: 'ls' })
      await $.prompt.submit(typed('next'))
      await clock.settle()
      expect(runs.length).toBe(ran)
    })

    test('the tool runs before the detection: the beneath tool answers while no status run has started', async ($, on) => {
      const { moveSession, clock } = engineWorld(on)
      const { reset } = stateWorld(on)
      const order: string[] = []
      on('tool.call', { tool: 'Bash' }, async () => {
        order.push('tool')
        return { result: { stdout: 'listed', stderr: '' } }
      })
      on('process.run', { argv: ['python3'] }, async (_$, e, next) => {
        if (e.argv.includes('status')) order.push('status')
        return next(e)
      })
      journaledWorld(on)
      await $.session.start(START)
      moveSession(MOVED)
      reset()
      order.length = 0
      await $.tool.call({ tool: 'Bash', tool_use_id: 'ls-1', command: 'ls' })
      expect(order).toEqual(['tool'])
      await clock.settle()
      expect(order).toEqual(['tool', 'status'])
    })

    test('the next prompt detects again, off its path; the prompt passes on unchanged and first', async ($, on) => {
      const { runs, classic, prompts, clock, before } = await clearedSession($, on)
      await $.prompt.submit(typed('go on'))
      expect(prompts.map(prompt => prompt['text'])).toEqual(['go on'])
      expect(statusRuns(runs).length).toBe(before)
      await clock.settle()
      expect(statusRuns(runs).length).toBe(before + 1)
      expect(await isStreamShown($)).toBe(true)
      expect(classic).toEqual([])
      const ran = runs.length
      await $.prompt.submit(typed('and again'))
      await clock.settle()
      expect(runs.length).toBe(ran)
    })

    test('the next clock tick detects again and draws the stream, one refresh for the tick', async ($, on) => {
      const { runs, classic, clock, before } = await clearedSession($, on)
      await clock.advance(60_000)
      expect(statusRuns(runs).length).toBe(before + 1)
      expect(await isStreamShown($)).toBe(true)
      expect(classic).toEqual([])
    })

    /**
     * A journaled session whose $.state is reset while its session id stays SESSION_ID (a
     * /clear the engine did not give a new id): no classic.SessionStart, the band empty.
     */
    const resetSameSession = async ($: Engine, on: On) => {
      const { clock } = engineWorld(on)
      const { reset } = stateWorld(on)
      const classic: unknown[] = []
      on('classic.SessionStart', async (_$, e) => {
        classic.push(e)
        return {}
      })
      const record = journaledWorld(on)
      appendWorld(on)
      await $.session.start(START)
      expect(await isStreamShown($)).toBe(true)
      reset()
      expect(await isStreamShown($)).toBe(false)
      return { ...record, classic, clock, before: statusRuns(record.runs).length, looked: record.asked.length }
    }

    test('a reset under the same id: the next tool call detects once, off its path, and a second one runs nothing more', async ($, on) => {
      const { runs, classic, clock, before } = await resetSameSession($, on)
      await $.tool.call({ tool: 'Bash', tool_use_id: 'ls-1', command: 'ls' })
      expect(statusRuns(runs).length).toBe(before)
      await clock.settle()
      expect(statusRuns(runs).length).toBe(before + 1)
      expect(await isStreamShown($)).toBe(true)
      expect(classic).toEqual([])
      const ran = runs.length
      await $.tool.call({ tool: 'Bash', tool_use_id: 'ls-2', command: 'ls' })
      await clock.settle()
      expect(runs.length).toBe(ran)
    })

    test('a reset under the same id: the next prompt detects once and passes on first', async ($, on) => {
      const { runs, classic, clock, before } = await resetSameSession($, on)
      await $.prompt.submit(typed('go on'))
      expect(statusRuns(runs).length).toBe(before)
      await clock.settle()
      expect(statusRuns(runs).length).toBe(before + 1)
      expect(await isStreamShown($)).toBe(true)
      expect(classic).toEqual([])
      const ran = runs.length
      await $.prompt.submit(typed('and again'))
      await clock.settle()
      expect(runs.length).toBe(ran)
    })

    test('a reset under the same id: the next clock tick detects once, one refresh for the tick', async ($, on) => {
      const { runs, classic, clock, before } = await resetSameSession($, on)
      await clock.advance(60_000)
      expect(statusRuns(runs).length).toBe(before + 1)
      expect(await isStreamShown($)).toBe(true)
      expect(classic).toEqual([])
    })

    test('two events after a reset under the same id schedule one detection', async ($, on) => {
      const { runs, clock, before } = await resetSameSession($, on)
      await $.tool.call({ tool: 'Bash', tool_use_id: 'ls-1', command: 'ls' })
      await $.prompt.submit(typed('go on'))
      await clock.settle()
      expect(statusRuns(runs).length).toBe(before + 1)
    })

    test('a project with no sidecar, state reset under the same id: no walk and no process on a tool call, a prompt or a tick', async ($, on) => {
      const { clock } = engineWorld(on)
      const { reset } = stateWorld(on)
      const asked: string[] = []
      // every existence check, recorded above the bare world (which answers the same: missing)
      on('fs.exists', { path: /^\// }, async (_$, e) => {
        asked.push(e.path)
        return { value: false }
      })
      const { runs } = bareWorld(on)
      appendWorld(on)
      await $.session.start(START)
      const atStart = asked.length
      reset()
      await $.tool.call({ tool: 'Bash', tool_use_id: 'ls-1', command: 'ls' })
      await $.prompt.submit(typed('go on'))
      await clock.advance(60_000)
      expect(asked.length).toBe(atStart)
      expect(runs).toEqual([])
    })

    test('an id that moves with the view still bound (no state reset): the id is noted, no process runs', async ($, on) => {
      const { moveSession, clock } = engineWorld(on)
      const { runs, asked } = journaledWorld(on)
      appendWorld(on)
      await $.session.start(START)
      const ran = runs.length
      const looked = asked.length
      moveSession(MOVED)
      await $.tool.call({ tool: 'Bash', tool_use_id: 'ls-1', command: 'ls' })
      await $.prompt.submit(typed('go on'))
      await clock.settle()
      expect(runs.length).toBe(ran)
      expect(asked.length).toBe(looked)
      expect(await isStreamShown($)).toBe(true)
    })

    test('the clock runs once per module load: /hud and a classic SessionStart start no second one', async ($, on) => {
      const { clock } = engineWorld(on)
      on('classic.SessionStart', async () => ({}))
      const { runs } = journaledWorld(on)
      await $.session.start(START)
      await $.classic.SessionStart({ source: 'clear' })
      await $.command.run(HUD_COMMAND)
      const before = statusRuns(runs).length
      await clock.advance(60_000)
      expect(statusRuns(runs).length).toBe(before + 1)
    })

    test('a project with no sidecar: after the id moves, a tool call and a prompt run no process', async ($, on) => {
      const { moveSession, clock } = engineWorld(on)
      stateWorld(on)
      const { runs } = bareWorld(on)
      appendWorld(on)
      await $.session.start(START)
      moveSession(MOVED)
      await $.tool.call({ tool: 'Bash', tool_use_id: 'ls-1', command: 'ls' })
      await $.prompt.submit(typed('go on'))
      await $.tool.call({ tool: 'Bash', tool_use_id: 'ls-2', command: 'ls' })
      await clock.settle()
      expect(runs).toEqual([])
    })

    test('a project with no sidecar looks for it once per session id, not on every event', async ($, on) => {
      const { moveSession, clock } = engineWorld(on)
      const asked: string[] = []
      // every existence check, recorded above the bare world (which answers the same: missing)
      on('fs.exists', { path: /^\// }, async (_$, e) => {
        asked.push(e.path)
        return { value: false }
      })
      bareWorld(on)
      appendWorld(on)
      await $.session.start(START)
      const atStart = asked.length
      await $.tool.call({ tool: 'Bash', tool_use_id: 'ls-1', command: 'ls' })
      await clock.settle()
      expect(asked.length).toBe(atStart)
      moveSession(MOVED)
      await $.tool.call({ tool: 'Bash', tool_use_id: 'ls-2', command: 'ls' })
      await clock.settle()
      const once = asked.length
      expect(once).toBeGreaterThan(atStart)
      await $.tool.call({ tool: 'Bash', tool_use_id: 'ls-3', command: 'ls' })
      await $.prompt.submit(typed('go on'))
      await clock.settle()
      expect(asked.length).toBe(once)
    })

    test('a session with no surface: a tool call and a prompt run nothing', async ($, on) => {
      const { moveSession, clock } = engineWorld(on, { surfaces: [] })
      const { reset } = stateWorld(on)
      const { runs, asked } = journaledWorld(on)
      appendWorld(on)
      await $.session.start({ ...START, surface: null })
      moveSession(MOVED)
      reset()
      await $.tool.call({ tool: 'Bash', tool_use_id: 'ls-1', command: 'ls' })
      await $.prompt.submit(typed('go on'))
      await clock.settle()
      expect(runs).toEqual([])
      expect(asked).toEqual([])
    })

    test('a session the engine cannot name is detected once, not on every event', async ($, on) => {
      const { moveSession, clock } = engineWorld(on)
      const { reset } = stateWorld(on)
      const { runs } = journaledWorld(on)
      appendWorld(on)
      await $.session.start(START)
      const before = statusRuns(runs).length
      // an empty id reads as unknown (null)
      moveSession('')
      reset()
      await $.tool.call({ tool: 'Bash', tool_use_id: 'ls-1', command: 'ls' })
      await clock.settle()
      const once = statusRuns(runs).length
      expect(once).toBe(before + 1)
      await $.tool.call({ tool: 'Bash', tool_use_id: 'ls-2', command: 'ls' })
      await $.prompt.submit(typed('go on'))
      await clock.settle()
      expect(statusRuns(runs).length).toBe(once)
    })
  })

  test('journal.py found in the plugin cache: newest version wins', async ($, on) => {
    engineWorld(on)
    on('fs.exists', { path: /journal\.py$/ }, async (_$, e) => ({ value: e.path.endsWith('/shipgate/0.14.1/scripts/journal.py') }))
    on('fs.list', async (_$, e) => {
      if (e.path?.endsWith('/shipgate')) return { value: [dir('0.9.0'), dir('0.14.1'), dir('0.13.6')] }
      return { deny: 'no such directory' }
    })
    const { runs } = journaledWorld(on)
    await $.session.start(START)
    expect(statusRuns(runs)[0]?.[1]).toMatch(/\/shipgate\/0\.14\.1\/scripts\/journal\.py$/)
  })

  test('a linked plugin folder: journal.py is found beside where the link lands', async ($, on) => {
    engineWorld(on)
    on('fs.stat', async (_$, e) => {
      if (e.path.endsWith('/shipgate-hud')) return { value: { kind: 'dir' as const, size: 0, mtimeMs: 0, isLink: true, realPath: '/real/pandora/shipgate-hud' } }
      return { deny: 'ENOENT' }
    })
    // the engine may hand the hook the path normalized (`..` folded) or as the plugin spelled it
    on('fs.exists', { path: /journal\.py$/ }, async (_$, e) => ({ value: /^\/real\/pandora\/(shipgate-hud\/\.\.\/)?shipgate\/scripts\/journal\.py$/.test(e.path) }))
    on('fs.list', async () => ({ deny: 'no such directory' }))
    const { runs } = journaledWorld(on)
    await $.session.start(START)
    expect(statusRuns(runs)[0]?.[1]).toBe('/real/pandora/shipgate-hud/../shipgate/scripts/journal.py')
  })

  test('nothing beside the plugin: journal.py is found in the config directory\'s plugin cache', async ($, on) => {
    engineWorld(on)
    mock.env(on, { CLAUDE_CONFIG_DIR: '/cfg', HOME: '/home/someone' })
    on('fs.stat', async () => ({ deny: 'ENOENT' }))
    on('fs.exists', { path: /journal\.py$/ }, async (_$, e) => ({ value: e.path === '/cfg/plugins/cache/pandora/shipgate/0.14.1/scripts/journal.py' }))
    on('fs.list', async (_$, e) => {
      if (e.path === '/cfg/plugins/cache') return { value: [dir('other-market'), dir('pandora')] }
      if (e.path === '/cfg/plugins/cache/pandora/shipgate') return { value: [dir('0.13.6'), dir('0.14.1')] }
      return { deny: 'no such directory' }
    })
    const { runs } = journaledWorld(on)
    await $.session.start(START)
    expect(statusRuns(runs)[0]?.[1]).toBe('/cfg/plugins/cache/pandora/shipgate/0.14.1/scripts/journal.py')
  })

  test('journal.py missing everywhere: the pane says so and the band stays empty', async ($, on) => {
    engineWorld(on)
    const runs: string[][] = []
    on('fs.exists', async (_$, e) => ({ value: e.path.endsWith('.claude/shipgate.json') }))
    on('fs.stat', async () => ({ deny: 'ENOENT' }))
    mock.env(on, {})
    on('fs.list', async () => ({ deny: 'no such directory' }))
    on('process.run', async (_$, e) => {
      runs.push([...e.argv])
      return ok('')
    })
    await $.session.start(START)
    expect(runs).toEqual([])
    const pane = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
    expect(await pane.find({ type: 'Text', text: /cannot find/ })).toBeDefined()
    await pane.unmount()
    const band = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...BAND })
    expect(await band.find({ key: 'open-hud' })).toBeUndefined()
    await band.unmount()
  })

  // D3: a cut while looking for journal.py read as "not found", and the gate passed.
  test('D3: a search for journal.py the person cut is a cut, not "journal.py not found"', async ($, on) => {
    engineWorld(on)
    on('fs.exists', { path: /\/shipgate\/scripts\/journal\.py$/ }, async () => ({ deny: '$.fs.exists(journal.py) aborted' }))
    const { runs } = journaledWorld(on)
    await $.session.start(START)
    expect(runs).toEqual([])
    const pane = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
    expect(await pane.find({ type: 'Text', text: /cannot find/ })).toBeUndefined()
    await pane.unmount()
  })

  test('a journal.py run that exits non-zero is an error even when its message ends in aborted', async ($, on) => {
    engineWorld(on)
    journalFaults(on, () => exits(exited(1, 'stream fix/aborted-run: journal (fix/aborted-run) aborted')))
    journaledWorld(on)
    await $.session.start(START)
    const pane = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
    expect(await pane.find({ type: 'Text', text: /shipgate-hud: .*\(fix\/aborted-run\) aborted/ })).toBeDefined()
    await pane.unmount()
  })

  test('a refresh the person cut (an aborted process run) shows no error and keeps the position', async ($, on) => {
    engineWorld(on)
    // a journal.py run that fails on demand, registered above the journaled world's answers
    let failure: string | null = null
    journalFaults(on, () => (failure === null ? null : rejects(failure)))
    const { runs } = journaledWorld(on)
    appendWorld(on)
    await $.session.start(START)
    failure = CUT_RUN
    await refreshByAppend($, 'cut-1')
    let pane = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
    expect(await pane.find({ type: 'Text', text: /shipgate-hud:/ })).toBeUndefined()
    expect(await pane.find({ type: 'Text', text: EXAMPLE_PLAN })).toBeDefined()
    await pane.unmount()
    // any other failure still shows, above the position read before it
    failure = 'journal database is locked'
    await refreshByAppend($, 'cut-2')
    pane = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
    expect(await pane.find({ type: 'Text', text: /journal database is locked/ })).toBeDefined()
    expect(await pane.find({ type: 'Text', text: EXAMPLE_PLAN })).toBeDefined()
    await pane.unmount()
    expect(runs.length).toBeGreaterThan(0)
  })

  describe('publish gate', () => {
    const BENEATH = { decision: 'allow' as const, reason: 'beneath' }
    const REFUSE = 'Refuse'
    const ONCE = 'Let it through once'
    type Answer = { label: string } | 'dismiss'

    /** The question an AskUserQuestion call carries. */
    const questionOf = (e: unknown): string => String(listOf(recordOf(e)?.['questions'])?.map(recordOf)[0]?.['question'] ?? '')

    /** The option labels an AskUserQuestion call offers, in order. */
    const optionsOf = (e: unknown): string[] =>
      (listOf(listOf(recordOf(e)?.['questions'])?.map(recordOf)[0]?.['options']) ?? []).map(option => String(recordOf(option)?.['label'] ?? option))

    /** The engine's verdict beneath the plugin, and the dialog answered with `answer`; the questions asked and the options each offered are recorded. */
    const gateWorld = (on: On, answer: Answer = { label: REFUSE }): { asked: string[]; offered: string[][] } => {
      const asked: string[] = []
      const offered: string[][] = []
      on('tool.check', { tool: 'Bash' }, async () => BENEATH)
      on('tool.call', { tool: 'AskUserQuestion' }, async (_$, e) => {
        const question = questionOf(e)
        asked.push(question)
        offered.push(optionsOf(e))
        return answer === 'dismiss' ? { deny: 'dismissed' } : { result: { answers: { [question]: answer.label } } }
      })
      return { asked, offered }
    }

    const check = ($: Engine, command: string) => $.tool.check({ tool: 'Bash', input: { command } })

    describe('an older shipgate (journal.py before 0.18.0, or before 0.21.0 for position)', () => {
      const ARGPARSE_POSITION = usageError("argument COMMAND: invalid choice: 'position' (choose from 'init', 'append', 'status')")
      const OUTDATED_WARNING = `shipgate-hud: shipgate is older than ${MIN_SHIPGATE_VERSION} — the HUD reads nothing and the publish gate is off.`
      const NOTICE = `shipgate is older than ${MIN_SHIPGATE_VERSION} · publish gate off`

      /** A brief as journal.py older than 0.18.0 prints it, over the example journal. */
      const olderBrief = (argv: readonly string[]) => exits(printed(JSON.stringify(olderStatus(statusOver([EXAMPLE_FEATURE])(argv)))))

      /** The pane shows the Outdated notice with `detail`, and the band its one line beside the hud button. */
      const expectOutdated = async ($: Engine, detail: string): Promise<void> => {
        const pane = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
        expect((await pane.find({ type: 'Text', text: OUTDATED_WARNING }))?.props.color).toBe('warning')
        expect(await pane.find({ type: 'Text', text: detail })).toBeDefined()
        expect(await pane.find({ type: 'Text', text: /refresh failed/ })).toBeUndefined()
        await pane.unmount()
        const band = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...BAND })
        expect(await band.find({ type: 'Text', text: NOTICE })).toBeDefined()
        expect(await band.find({ key: 'open-hud' })).toBeDefined()
        await band.unmount()
      }

      test('argparse refuses position: Outdated in the pane and the band, and a push passes with no dialog', async ($, on) => {
        engineWorld(on)
        const { faulted } = journalFaults(on, argv => (argv.includes('position') ? exits(ARGPARSE_POSITION) : null))
        journaledWorld(on)
        const { asked } = gateWorld(on)
        await $.session.start(START)
        expect(positionRuns(faulted).length).toBe(1)
        await expectOutdated($, 'journal.py does not know position')
        expect(await check($, 'git push')).toMatchObject(BENEATH)
        expect(asked).toEqual([])
      })

      test('argparse refuses --session: Outdated, and nothing more is asked of that journal.py', async ($, on) => {
        engineWorld(on)
        const { faulted } = journalFaults(on, argv => (flagValues(argv, 'session').length > 0 ? exits(usageError('unrecognized arguments: --session=session-a')) : null))
        const { runs } = journaledWorld(on)
        const { asked } = gateWorld(on)
        await $.session.start(START)
        // the one status call was refused, and nothing was asked after it
        expect(statusRuns(faulted).length).toBe(1)
        expect(statusRuns(runs)).toEqual([])
        expect(positionRuns(runs)).toEqual([])
        await expectOutdated($, 'journal.py does not know --session=session-a')
        expect(await check($, 'git push')).toMatchObject(BENEATH)
        expect(asked).toEqual([])
      })

      test('a pre-0.18 status (no nested_matches; no publish or lifecycle per feature): Outdated through a refresh, no position asked', async ($, on) => {
        engineWorld(on)
        journalFaults(on, argv => (argv.includes('status') ? olderBrief(argv) : null))
        const { runs } = journaledWorld(on)
        const { asked } = gateWorld(on)
        await $.session.start(START)
        expect(positionRuns(runs)).toEqual([])
        await expectOutdated($, 'journal.py status --json printed no nested_matches key')
        expect(await check($, 'git push')).toMatchObject(BENEATH)
        expect(asked).toEqual([])
      })

      // FR-014: a journal.py older than 0.21.0 prints no trace in position: Outdated, naming 0.21.0
      test('a pre-0.21 position (no trace key): Outdated in the pane and the band, the lookup cleared, a push passes with no dialog', async ($, on) => {
        engineWorld(on)
        const { trace: _trace, dispositions: _dispositions, ...older } = EXAMPLE_POSITION
        journalFaults(on, argv => (argv.includes('position') ? exits(printed(JSON.stringify({ ...older, stream: EXAMPLE_STREAM }))) : null))
        const { runs, asked: paths } = journaledWorld(on)
        const { asked } = gateWorld(on)
        appendWorld(on)
        await $.session.start(START)
        expect(MIN_SHIPGATE_VERSION).toBe('0.21.0')
        await expectOutdated($, 'journal.py position --json printed no trace key')
        // the lookup was cleared: the next refresh searches for journal.py again
        const searched = paths.filter(path => path.endsWith('/journal.py')).length
        await refreshByAppend($)
        expect(paths.filter(path => path.endsWith('/journal.py')).length).toBeGreaterThan(searched)
        expect(statusRuns(runs).length).toBe(2)
        expect(await check($, 'git push')).toMatchObject(BENEATH)
        expect(asked).toEqual([])
      })

      test('nested_matches present but null is a BadShape, not Outdated: the refresh failed, and a push is held', async ($, on) => {
        engineWorld(on)
        journalFaults(on, argv => (argv.includes('status') ? exits(printed(JSON.stringify({ ...statusOver([EXAMPLE_FEATURE])(argv), nested_matches: null }))) : null))
        journaledWorld(on)
        const { asked } = gateWorld(on)
        await $.session.start(START)
        const pane = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
        expect(await pane.find({ type: 'Text', text: /refresh failed — journal\.py printed a shape this HUD does not read at \$\.nested_matches/ })).toBeDefined()
        expect(await pane.find({ type: 'Text', text: OUTDATED_WARNING })).toBeUndefined()
        await pane.unmount()
        const verdict = await check($, 'git push')
        expect(asked.length).toBe(1)
        expect(asked[0]).toContain('$.nested_matches')
        expect(verdict.decision).toBe('deny')
      })

      test('a target read that shows an older journal.py passes the push with no dialog', async ($, on) => {
        engineWorld(on)
        // the refresh (the session's own branch) reads a 0.18 brief; the pushed branch's read does not
        journalFaults(on, argv => (flagValues(argv, 'branch')[0] === 'feature/x' ? olderBrief(argv) : null))
        const { runs } = journaledWorld(on)
        const { asked } = gateWorld(on)
        await $.session.start(START)
        expect(await check($, 'git push origin feature/x')).toMatchObject(BENEATH)
        expect(asked).toEqual([])
        // the session's own stream was read and is held: only the outdated read let the push through
        expect(positionRuns(runs).length).toBeGreaterThan(0)
      })

      test('a target read with another shape still holds: a BadShape is no version sign', async ($, on) => {
        engineWorld(on)
        journalFaults(on, argv =>
          flagValues(argv, 'branch')[0] === 'feature/x' ? exits(printed(JSON.stringify({ ...statusOver([EXAMPLE_FEATURE])(argv), nested_matches: 'x' }))) : null,
        )
        journaledWorld(on)
        const { asked } = gateWorld(on)
        await $.session.start(START)
        const verdict = await check($, 'git push origin feature/x')
        expect(asked.length).toBe(1)
        expect(asked[0]).toContain('$.nested_matches')
        expect(verdict.decision).toBe('deny')
      })

      test('after Outdated, a newer journal.py installed beside the old one is found on the next refresh', async ($, on) => {
        engineWorld(on)
        mock.env(on, { CLAUDE_CONFIG_DIR: '/cfg' })
        const CACHE = '/cfg/plugins/cache/market/shipgate'
        const OLD = `${CACHE}/0.17.0/scripts/journal.py`
        const NEW = `${CACHE}/0.18.0/scripts/journal.py`
        let isUpdated = false
        // no checkout beside the plugin: only the plugin cache holds shipgate; the old version stays after the update
        on('fs.exists', { path: /journal\.py$/ }, async (_$, e) => ({ value: e.path === OLD || (isUpdated && e.path === NEW) }))
        on('fs.list', async (_$, e) => {
          if (e.path === '/cfg/plugins/cache') return { value: [dir('market')] }
          if (e.path === CACHE) return { value: isUpdated ? [dir('0.17.0'), dir('0.18.0')] : [dir('0.17.0')] }
          return { deny: 'no such directory' }
        })
        journalFaults(on, argv => (argv[1] !== OLD ? null : argv.includes('status') ? olderBrief(argv) : exits(ARGPARSE_POSITION)))
        const { runs } = journaledWorld(on)
        appendWorld(on)
        await $.session.start(START)
        await expectOutdated($, 'journal.py status --json printed no nested_matches key')
        isUpdated = true
        await refreshByAppend($)
        // the lookup was cleared on Outdated: the search ran again and found the newest version
        expect(statusRuns(runs).map(argv => argv[1])).toEqual([NEW])
        const band = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...BAND })
        expect(await band.find({ type: 'Text', text: /feat\/example-stream/ })).toBeDefined()
        await band.unmount()
      })
    })

    /** A journal whose example stream is reviewed: the status brief and the position both say authorized. */
    const REVIEWED = {
      status: statusOver([featureOf(EXAMPLE_STREAM, AUTHORIZED)]),
      position: (stream: string): PositionJson => ({ ...EXAMPLE_POSITION, stream, publish: AUTHORIZED }),
    }

    test('no sidecar: a push passes to the verdict beneath, no process runs, nobody is asked', async ($, on) => {
      engineWorld(on)
      const { runs } = bareWorld(on)
      const { asked } = gateWorld(on)
      await $.session.start(START)
      expect(await check($, 'git push')).toMatchObject(BENEATH)
      expect(runs).toEqual([])
      expect(asked).toEqual([])
    })

    test('a sidecar with "db": null: a push passes to the verdict beneath as with no sidecar, no process runs, nobody is asked', async ($, on) => {
      engineWorld(on)
      const { runs } = journaledWorld(on, { sidecar: () => NO_JOURNAL_SIDECAR })
      const { asked } = gateWorld(on)
      // before any detection: the gate locates the project itself
      expect(await check($, 'git push')).toMatchObject(BENEATH)
      await $.session.start(START)
      expect(await check($, 'gh pr create --fill')).toMatchObject(BENEATH)
      expect(runs).toEqual([])
      expect(asked).toEqual([])
    })

    // #158: the no-op path, pinned on the untouched hooks before the lead hold; it holds before and after.
    const NO_OP_COMMANDS = ['git push', 'git push origin v1', 'git push --tags', 'git push origin --delete feature/x', 'gh pr create --fill']

    test('#158 pin: no sidecar: each publish form passes to the verdict beneath, unchanged; no read, no process, no dialog, no text', async ($, on) => {
      const { statuses } = engineWorld(on)
      const reads: string[] = []
      on('fs.read', async (_$, e) => {
        reads.push(e.path)
        return { deny: `no such file: ${e.path}` }
      })
      const { runs } = bareWorld(on)
      const { asked } = gateWorld(on)
      const verdicts: unknown[] = []
      // before any detection (the gate locates the project itself), then after session.start
      for (const command of NO_OP_COMMANDS) verdicts.push(await check($, command))
      await $.session.start(START)
      for (const command of NO_OP_COMMANDS) verdicts.push(await check($, command))
      expect(verdicts).toEqual([...NO_OP_COMMANDS, ...NO_OP_COMMANDS].map(() => BENEATH))
      expect(reads).toEqual([])
      expect(runs).toEqual([])
      expect(asked).toEqual([])
      expect(statuses).toEqual([])
    })

    test('#158 pin: "db": null: each publish form passes to the verdict beneath, unchanged; no process, no dialog, no text', async ($, on) => {
      const { statuses } = engineWorld(on)
      const { runs } = journaledWorld(on, { sidecar: () => NO_JOURNAL_SIDECAR })
      const { asked } = gateWorld(on)
      const verdicts: unknown[] = []
      // before any detection (the gate locates the project itself), then after session.start
      for (const command of NO_OP_COMMANDS) verdicts.push(await check($, command))
      await $.session.start(START)
      for (const command of NO_OP_COMMANDS) verdicts.push(await check($, command))
      expect(verdicts).toEqual([...NO_OP_COMMANDS, ...NO_OP_COMMANDS].map(() => BENEATH))
      expect(runs).toEqual([])
      expect(asked).toEqual([])
      expect(statuses).toEqual([])
    })

    test('a sidecar read the person cut holds the push, never passes it as "no journal"', async ($, on) => {
      engineWorld(on)
      on('fs.read', { path: /\/\.claude\/shipgate\.json$/ }, async () => ({ deny: '$.fs.read(.claude/shipgate.json) aborted' }))
      const { runs } = journaledWorld(on)
      const { asked } = gateWorld(on)
      const verdict = await check($, 'git push')
      expect(runs).toEqual([])
      expect(asked.length).toBe(1)
      expect(asked[0]).toContain('the journal read was cut before it finished')
      expect(verdict.decision).toBe('deny')
    })

    test('an unreviewed stream: the push is held and the dialog names the stream and the command', async ($, on) => {
      engineWorld(on)
      const { runs } = journaledWorld(on)
      const { asked } = gateWorld(on)
      await $.session.start(START)
      const before = statusRuns(runs).length
      const verdict = await check($, 'cd x && git push -u origin feature/x')
      // a refresh for the session's own stream, then one status call for the branch the command publishes
      expect(statusRuns(runs).length).toBe(before + 2)
      expect(statusRuns(runs).at(-1)?.slice(2)).toEqual(['status', '--json', '--branch=feature/x'])
      // `feature/x` has no stream: the session's own decides
      expect(asked.length).toBe(1)
      expect(asked[0]).toContain('feat/example-stream')
      expect(asked[0]).toContain('git push')
      expect(verdict.decision).toBe('deny')
      expect(verdict.reason).toContain('feat/example-stream')
      expect(verdict.reason).toContain('journal.py append --type review-verdict')
    })

    for (const [name, answer, decision] of [
      ['Refuse', { label: REFUSE }, 'deny'],
      ['free text', { label: 'Other text' }, 'deny'],
      ['a dismissed dialog', 'dismiss', 'deny'],
      ['Let it through once', { label: ONCE }, 'allow'],
    ] as const) {
      test(`an unreviewed stream, answered with ${name}: ${decision}`, async ($, on) => {
        engineWorld(on)
        journaledWorld(on)
        const { asked } = gateWorld(on, answer)
        await $.session.start(START)
        const verdict = await check($, 'gh pr create --fill')
        expect(asked.length).toBe(1)
        if (decision === 'allow') expect(verdict).toMatchObject(BENEATH)
        else expect(verdict.decision).toBe('deny')
      })
    }

    test('let through once is not remembered: the next push asks again', async ($, on) => {
      engineWorld(on)
      journaledWorld(on)
      const { asked } = gateWorld(on, { label: ONCE })
      await $.session.start(START)
      await check($, 'git push')
      await check($, 'git push')
      expect(asked.length).toBe(2)
    })

    test('a reviewed stream: the push passes to the verdict beneath without a dialog', async ($, on) => {
      engineWorld(on)
      journaledWorld(on, REVIEWED)
      const { asked } = gateWorld(on)
      await $.session.start(START)
      expect(await check($, 'git push')).toMatchObject(BENEATH)
      expect(asked).toEqual([])
    })

    test('a command that publishes nothing: no refresh, no dialog', async ($, on) => {
      engineWorld(on)
      const { runs } = journaledWorld(on)
      const { asked } = gateWorld(on)
      await $.session.start(START)
      const before = runs.length
      expect(await check($, 'git pull')).toMatchObject(BENEATH)
      expect(await check($, 'gh pr list')).toMatchObject(BENEATH)
      expect(runs.length).toBe(before)
      expect(asked).toEqual([])
    })

    test('a journal that cannot be read: the push is held, the reason carries the error', async ($, on) => {
      engineWorld(on)
      journalFaults(on, () => exits(exited(1, 'journal database not found')))
      journaledWorld(on)
      const { asked } = gateWorld(on)
      await $.session.start(START)
      const verdict = await check($, 'git push')
      expect(asked.length).toBe(1)
      expect(asked[0]).toContain('journal database not found')
      expect(verdict.decision).toBe('deny')
      expect(verdict.reason).toContain('journal database not found')
    })

    test('no journal.py found: the push passes to the verdict beneath without a dialog', async ($, on) => {
      engineWorld(on)
      const runs: string[][] = []
      on('fs.exists', async (_$, e) => ({ value: e.path.endsWith('.claude/shipgate.json') }))
      on('fs.stat', async () => ({ deny: 'ENOENT' }))
      mock.env(on, {})
      on('fs.list', async () => ({ deny: 'no such directory' }))
      on('process.run', async (_$, e) => {
        runs.push([...e.argv])
        return ok('')
      })
      const { asked } = gateWorld(on)
      await $.session.start(START)
      expect(await check($, 'git push')).toMatchObject(BENEATH)
      expect(asked).toEqual([])
      expect(runs).toEqual([])
    })

    test('a session that draws nowhere: the push passes, no process runs, nobody is asked', async ($, on) => {
      engineWorld(on, { surfaces: [] })
      const { runs } = journaledWorld(on)
      const { asked } = gateWorld(on)
      await $.session.start({ ...START, surface: null })
      expect(await check($, 'git push')).toMatchObject(BENEATH)
      expect(runs).toEqual([])
      expect(asked).toEqual([])
    })

    // D5: the surface was a boolean only session.start set, so after a plugin reload (module
    // state empty, no session.start) the gate stayed open.
    test('D5: with no session.start since the module loaded, a session that draws still has its push held', async ($, on) => {
      engineWorld(on)
      journaledWorld(on)
      const { asked } = gateWorld(on)
      const verdict = await check($, 'git push')
      expect(asked.length).toBe(1)
      expect(asked[0]).toContain('feat/example-stream')
      expect(verdict.decision).toBe('deny')
    })

    test('a worker subagent\'s push is held like the main loop\'s (FR-025)', async ($, on) => {
      engineWorld(on)
      journaledWorld(on)
      const agents: (string | undefined)[] = []
      on('tool.check', { tool: 'Bash' }, async (_$, e) => {
        agents.push(e.agentId)
        return BENEATH
      })
      const { asked } = gateWorld(on, { label: ONCE })
      await $.session.start(START)
      const verdict = await $.tool.check({ tool: 'Bash', input: { command: 'git push' }, agentId: 'worker-1' })
      expect(asked.length).toBe(1) // the person is asked in the main dialog
      expect(verdict).toMatchObject(BENEATH) // let through once
      expect(agents).toEqual(['worker-1']) // the call carried the worker's loop to the end
    })

    test('a reviewed stream whose refresh is cut: the push is held, never passed on the old position', async ($, on) => {
      engineWorld(on)
      let failure: string | null = null
      journalFaults(on, () => (failure === null ? null : rejects(failure)))
      journaledWorld(on, REVIEWED)
      const { asked } = gateWorld(on)
      await $.session.start(START)
      expect(await check($, 'git push')).toMatchObject(BENEATH) // reviewed: passes while the journal answers
      failure = CUT_RUN
      const verdict = await check($, 'git push')
      expect(asked.length).toBe(1)
      expect(asked[0]).toContain('the journal read was cut before it finished')
      expect(verdict.decision).toBe('deny')
      expect(verdict.reason).toContain('the journal read was cut before it finished')
    })

    test('D3: a search for journal.py the person cut holds the push, never passes it as "no journal.py"', async ($, on) => {
      engineWorld(on)
      on('fs.exists', { path: /\/shipgate\/scripts\/journal\.py$/ }, async () => ({ deny: '$.fs.exists(journal.py) aborted' }))
      const { runs } = journaledWorld(on)
      const { asked } = gateWorld(on)
      const verdict = await check($, 'git push')
      expect(runs).toEqual([])
      expect(asked.length).toBe(1)
      expect(asked[0]).toContain('the journal read was cut before it finished')
      expect(verdict.decision).toBe('deny')
    })

    test('no stream for this session and none for the branch: the push passes to the verdict beneath without a dialog', async ($, on) => {
      engineWorld(on)
      journaledWorld(on, { status: statusOver([featureOf('feature/other-stream')]) })
      const { asked } = gateWorld(on)
      await $.session.start(START)
      expect(await check($, 'git push')).toMatchObject(BENEATH)
      expect(asked).toEqual([])
    })

    // D2: the gate read the band's stream, whatever branch the command published.
    test('D2: a bound session that publishes another branch is held against that branch\'s stream', async ($, on) => {
      engineWorld(on)
      journaledWorld(on, { status: statusOver([EXAMPLE_FEATURE, featureOf('feat/other-stream')]) })
      const { asked } = gateWorld(on)
      await $.session.start(START)
      const verdict = await check($, 'git push origin feat/other-stream')
      expect(asked.length).toBe(1)
      expect(asked[0]).toContain('stream feat/other-stream')
      expect(asked[0]).not.toContain('feat/example-stream')
      expect(verdict.reason).toContain('feat/other-stream')
    })

    test('D2: a held session that publishes a branch whose stream is authorized passes', async ($, on) => {
      engineWorld(on)
      journaledWorld(on, { status: statusOver([EXAMPLE_FEATURE, featureOf('feat/other-stream', AUTHORIZED)]) })
      const { asked } = gateWorld(on)
      await $.session.start(START)
      expect(await check($, 'git push origin +refs/heads/feat/other-stream:feat/other-stream')).toMatchObject(BENEATH)
      expect(asked).toEqual([])
    })

    /** The branches the gate read a target's stream for, in order: `status --branch` runs with no session and no nested branch. */
    const targetBranches = (runs: readonly string[][]): string[] =>
      statusRuns(runs)
        .filter(argv => flagValues(argv, 'session').length === 0 && flagValues(argv, 'nested-branch').length === 0)
        .flatMap(argv => [...flagValues(argv, 'branch')])

    /** Two streams beside the session's own: `feat/a-stream` authorized, `feat/b-stream` held. */
    const TWO_STREAMS = { status: statusOver([EXAMPLE_FEATURE, featureOf('feat/a-stream', AUTHORIZED), featureOf('feat/b-stream')]) }

    // R1-F1: the scan stopped at the first publish command, so the gate checked `a` and `b` published unchecked.
    for (const command of ['git push origin feat/a-stream && git push origin feat/b-stream', 'git push origin feat/a-stream; gh pr create --head feat/b-stream']) {
      test(`R1-F1: ${JSON.stringify(command)} is held, and the dialog names the second command's stream`, async ($, on) => {
        engineWorld(on)
        const { runs } = journaledWorld(on, TWO_STREAMS)
        const { asked } = gateWorld(on)
        await $.session.start(START)
        const before = runs.length
        const verdict = await check($, command)
        // one status call per branch the line publishes, in line order
        expect(targetBranches(runs.slice(before))).toEqual(['feat/a-stream', 'feat/b-stream'])
        expect(asked.length).toBe(1)
        expect(asked[0]).toContain('stream feat/b-stream')
        expect(asked[0]).not.toContain('feat/a-stream')
        expect(asked[0]).not.toContain('feat/example-stream')
        expect(verdict.decision).toBe('deny')
        expect(verdict.reason).toContain('feat/b-stream')
      })
    }

    // R2-N1: one "Let it through once" passes the whole line, but the dialog named the first held stream only.
    const TWO_HELD = { status: statusOver([EXAMPLE_FEATURE, featureOf('feat/a-stream'), featureOf('feat/b-stream')]) }
    const TWO_PUSHES = 'git push origin feat/a-stream && git push origin feat/b-stream'

    test('R2-N1: a line with two unreviewed streams: the dialog and the deny name both', async ($, on) => {
      engineWorld(on)
      journaledWorld(on, TWO_HELD)
      const { asked } = gateWorld(on)
      await $.session.start(START)
      const verdict = await check($, TWO_PUSHES)
      expect(asked.length).toBe(1)
      expect(asked[0]).toContain('`git push` for stream feat/a-stream')
      expect(asked[0]).toContain('`git push` for stream feat/b-stream')
      expect(verdict.decision).toBe('deny')
      expect(verdict.reason).toContain('stream feat/a-stream')
      expect(verdict.reason).toContain('stream feat/b-stream')
      expect(verdict.reason).not.toContain('--type gate-decision')
    })

    test('R2-N1: one "Let it through once", asked over both streams, lets the line through', async ($, on) => {
      engineWorld(on)
      journaledWorld(on, TWO_HELD)
      const { asked } = gateWorld(on, { label: ONCE })
      await $.session.start(START)
      expect(await check($, TWO_PUSHES)).toMatchObject(BENEATH)
      expect(asked.length).toBe(1)
      expect(asked[0]).toContain('stream feat/a-stream')
      expect(asked[0]).toContain('stream feat/b-stream')
    })

    // HUD ADR 0010: "Approve publishing" records the user's approval on each held stream, then lets the line through.
    const APPROVE = 'Approve publishing'

    /** journal.py `append` runs among the recorded runs, in order. */
    const appendRuns = (runs: readonly string[][]): string[][] => runs.filter(argv => argv[0] === 'python3' && argv[2] === 'append')

    /** The payload an approval records, naming the held commands. */
    const approvalOf = (heads: string): Record<string, string> => ({
      gate: 'publish',
      decision: 'publish',
      raised_by: 'user',
      mode: 'ask',
      source: 'dialog',
      question: `${heads} held by the shipgate-hud publish gate`,
    })

    /** The `--data` payload of an append run, parsed. */
    const dataOf = (argv: readonly string[]): unknown => JSON.parse(argv[argv.indexOf('--data') + 1] ?? 'null')

    test('ADR 0010: an unreviewed stream is offered three answers; Approve publishing records one marked decision by the user, then passes', async ($, on) => {
      engineWorld(on)
      const { runs, cwds, envs } = journaledWorld(on)
      const { asked, offered } = gateWorld(on, { label: APPROVE })
      await $.session.start(START)
      const verdict = await check($, 'git push')
      expect(offered).toEqual([[REFUSE, ONCE, APPROVE]])
      expect(asked[0]).toContain('"Approve publishing" records your approval on stream feat/example-stream')
      expect(verdict).toMatchObject(BENEATH)
      const appends = appendRuns(runs)
      expect(appends.length).toBe(1)
      const [append] = appends
      if (append === undefined) throw new Error('no append')
      expect(append[1]?.endsWith('/shipgate/scripts/journal.py')).toBe(true)
      expect(append.slice(2, -1)).toEqual(['append', '--stream', 'feat/example-stream', '--type', 'gate-decision', '--actor', 'user', '--data'])
      expect(dataOf(append)).toEqual(approvalOf('git push'))
      // in the project root, as every journal run
      const at = runs.indexOf(append)
      expect(cwds[at]).toBe(START.cwd)
      // #46: the engine sets no session variable for a mod's child, so the append carries
      // this session's id, and journal.py records the approving session from it
      expect(envs[at]).toEqual({ CLAUDE_CODE_SESSION_ID: SESSION_ID })
      // the reads set no variable: they name the session in `--session` where it matters
      expect(envs.filter((_, index) => index !== at)).toEqual(runs.filter((_, index) => index !== at).map(() => undefined))
      // then a refresh, so the pane shows the stream authorized
      expect(runs.slice(at + 1).some(argv => argv[0] === 'python3' && argv.includes('status'))).toBe(true)
    })

    // A mod's child inherits the host's environment, which may carry the id of the session
    // whose shell started this one: the run blanks it rather than leave it to that.
    for (const [name, id] of [['a blank', '  '], ['an empty', '']] as const) {
      test(`#46: an approval in a session the engine names with ${name} id sets the session variable blank`, async ($, on) => {
        engineWorld(on, { sessionId: id })
        const { runs, envs } = journaledWorld(on)
        gateWorld(on, { label: APPROVE })
        await $.session.start(START)
        expect(await check($, 'git push')).toMatchObject(BENEATH)
        const at = runs.findIndex(argv => argv[0] === 'python3' && argv[2] === 'append')
        expect(at).toBeGreaterThanOrEqual(0)
        expect(envs[at]).toEqual({ CLAUDE_CODE_SESSION_ID: '' })
      })
    }

    test('ADR 0010: a line on two unreviewed streams: one approval per stream, in line order', async ($, on) => {
      engineWorld(on)
      const { runs } = journaledWorld(on, TWO_HELD)
      gateWorld(on, { label: APPROVE })
      await $.session.start(START)
      expect(await check($, TWO_PUSHES)).toMatchObject(BENEATH)
      const appends = appendRuns(runs)
      expect(appends.map(argv => argv[argv.indexOf('--stream') + 1])).toEqual(['feat/a-stream', 'feat/b-stream'])
      expect(appends.map(dataOf)).toEqual([approvalOf('git push'), approvalOf('git push')])
    })

    test('ADR 0010: a stream two commands of the line hold is approved once, naming both commands', async ($, on) => {
      engineWorld(on)
      const { runs } = journaledWorld(on)
      gateWorld(on, { label: APPROVE })
      await $.session.start(START)
      expect(await check($, 'git push && gh pr create --fill')).toMatchObject(BENEATH)
      const appends = appendRuns(runs)
      expect(appends.length).toBe(1)
      expect(appends[0]?.[appends[0].indexOf('--stream') + 1]).toBe('feat/example-stream')
      expect(dataOf(appends[0] ?? [])).toEqual(approvalOf('git push and gh pr create'))
    })

    test('ADR 0010: only an unreadable journal: two answers, no approval offered; that label typed refuses and records nothing', async ($, on) => {
      engineWorld(on)
      const { faulted } = journalFaults(on, () => exits(exited(1, 'journal database not found')))
      const { runs } = journaledWorld(on)
      const { offered } = gateWorld(on, { label: APPROVE })
      await $.session.start(START)
      const verdict = await check($, 'git push')
      expect(offered).toEqual([[REFUSE, ONCE]])
      expect(verdict.decision).toBe('deny')
      expect(appendRuns([...faulted, ...runs])).toEqual([])
    })

    for (const [name, fault] of [
      ['exits non-zero', exits(exited(1, 'error: the journal is locked'))],
      ['is rejected', rejects('python3 could not start')],
    ] as const) {
      test(`ADR 0010: an approval whose append ${name} still lets the line through`, async ($, on) => {
        engineWorld(on)
        const { faulted } = journalFaults(on, argv => (argv[2] === 'append' ? fault : null))
        journaledWorld(on)
        const { asked } = gateWorld(on, { label: APPROVE })
        await $.session.start(START)
        expect(await check($, 'git push')).toMatchObject(BENEATH)
        expect(appendRuns(faulted).length).toBe(1)
        expect(asked.length).toBe(1)
      })
    }

    test('ADR 0010: Let it through once passes and records nothing', async ($, on) => {
      engineWorld(on)
      const { runs } = journaledWorld(on, TWO_HELD)
      const { offered } = gateWorld(on, { label: ONCE })
      await $.session.start(START)
      expect(await check($, TWO_PUSHES)).toMatchObject(BENEATH)
      expect(offered).toEqual([[REFUSE, ONCE, APPROVE]])
      expect(appendRuns(runs)).toEqual([])
    })

    test('ADR 0010: Refuse and a dismissed dialog record nothing', async ($, on) => {
      engineWorld(on)
      const { runs } = journaledWorld(on)
      gateWorld(on, 'dismiss')
      await $.session.start(START)
      expect((await check($, 'git push')).decision).toBe('deny')
      expect(appendRuns(runs)).toEqual([])
    })

    test('R1-F1: a line whose every publish is authorized passes without a dialog', async ($, on) => {
      engineWorld(on)
      journaledWorld(on, { status: statusOver([EXAMPLE_FEATURE, featureOf('feat/a-stream', AUTHORIZED), featureOf('feat/b-stream', AUTHORIZED)]) })
      const { asked } = gateWorld(on)
      await $.session.start(START)
      expect(await check($, 'git push origin feat/a-stream && git push origin feat/b-stream')).toMatchObject(BENEATH)
      expect(asked).toEqual([])
    })

    test('R1-F1: a branch two publishes name is read once', async ($, on) => {
      engineWorld(on)
      // every checkout is on feat/example-stream: the bare push publishes it too
      const { runs } = journaledWorld(on, REVIEWED)
      const { asked } = gateWorld(on)
      await $.session.start(START)
      const before = runs.length
      expect(await check($, 'git push && git push origin feat/example-stream && git push -u origin feat/example-stream && gh pr create --fill')).toMatchObject(BENEATH)
      expect(targetBranches(runs.slice(before))).toEqual(['feat/example-stream'])
      expect(asked).toEqual([])
    })

    // R1-F4: a path that climbed above `/` normalized to `..`, so `git -C ..` read the session root's parent.
    test('R1-F4: a `git -C` path that climbs above / stops at /, as POSIX does', async ($, on) => {
      engineWorld(on)
      const { runs } = journaledWorld(on)
      gateWorld(on)
      await $.session.start(START)
      await check($, 'git -C ../../../../x push')
      expect(gitDirs(runs).at(-1)).toBe('/x')
    })

    test('a target the gate cannot resolve falls back to the session\'s stream', async ($, on) => {
      engineWorld(on)
      const { runs } = journaledWorld(on)
      const { asked } = gateWorld(on)
      await $.session.start(START)
      const before = statusRuns(runs).length
      await check($, 'git push --all')
      // the refresh only: `--all` names no one branch, so no status call for a target
      expect(statusRuns(runs).length).toBe(before + 1)
      expect(asked[0]).toContain('stream feat/example-stream')
    })

    // D4: the gate read two atoms in two awaits, and a parallel refresh could write between them.
    // It now decides from the value of the refresh that covers its own request.
    test('D4: a check during a refresh decides on the trailing refresh that covers it, never the one already running', async ($, on) => {
      engineWorld(on)
      let release: () => void = () => {}
      const held = new Promise<void>(resolve => {
        release = resolve
      })
      let isHolding = false
      // the position run of the refresh in flight reads the journal, then waits
      on('process.run', { argv: ['python3'] }, async (_$, e, next) => {
        if (!isHolding || !e.argv.includes('position')) return next(e)
        isHolding = false
        const answer = await next(e)
        await held
        return answer
      })
      let publish = AUTHORIZED
      journaledWorld(on, { position: stream => ({ ...EXAMPLE_POSITION, stream, publish }) })
      appendWorld(on)
      const { asked } = gateWorld(on)
      await $.session.start(START)
      isHolding = true
      const appended = refreshByAppend($) // reads the stream as authorized, then waits
      await sleep(20)
      publish = { kind: 'held' } // the journal moves on: the stream is held now
      // `--all` names no one branch: the session's own stream decides
      const verdict = check($, 'git push --all')
      await sleep(20)
      release()
      await appended
      expect((await verdict).decision).toBe('deny')
      expect(asked.length).toBe(1)
      expect(asked[0]).toContain('stream feat/example-stream')
    })

    // D14: the hold named the stale stream when the refresh had failed, and told the model to record a verdict.
    test('D14: a stale position under a failed refresh: the hold names the failure, never the stale stream', async ($, on) => {
      engineWorld(on)
      let failure: string | null = null
      journalFaults(on, () => (failure === null ? null : exits(exited(1, failure))))
      journaledWorld(on)
      const { asked } = gateWorld(on)
      await $.session.start(START)
      failure = 'sqlite3.OperationalError: database is locked'
      // `--all` names no one branch: the session's own stream decides, and its refresh failed
      const verdict = await check($, 'git push --all')
      expect(asked.length).toBe(1)
      expect(asked[0]).toContain('database is locked')
      expect(asked[0]).not.toContain('feat/example-stream')
      expect(verdict.decision).toBe('deny')
      expect(verdict.reason).toContain('database is locked')
      expect(verdict.reason).not.toContain('append --type review-verdict')
      // the pane still draws the stale position, under the failure
      const pane = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
      expect(await pane.find({ type: 'Text', text: /database is locked/ })).toBeDefined()
      expect(await pane.find({ type: 'Text', text: EXAMPLE_PLAN })).toBeDefined()
      await pane.unmount()
    })

    // #158 (HUD ADR 0005, amendment A): a lead stream takes no go. The world is hand-built from
    // the example entries with `kind` set, the checkout on `main`, this session bound to the lead.
    describe('a lead stream (#158)', () => {
      const LEAD = 'lead/x'
      const WORK = 'feat/work-stream'
      /** A status entry or a position with the `kind` journal.py prints since shipgate 0.58.0, or any other value. */
      type Kinded<A> = A & { readonly kind: unknown }
      const kinded = (feature: FeatureJson, kind: unknown): FeatureJson => {
        const entry: Kinded<FeatureJson> = { ...feature, kind }
        return entry
      }
      const leadFeature = (publish: FeatureJson['publish']): FeatureJson => kinded(featureOf(LEAD, publish), 'lead')
      const leadPosition = (stream: string, publish: PositionJson['publish'], kind: unknown): PositionJson => {
        const doc: Kinded<PositionJson> = { ...EXAMPLE_POSITION, stream, publish, kind }
        return doc
      }
      /** The lead world: the lead stream (with or without a user go), the work streams beside it, this session bound to the lead. */
      const leadWorld = (on: On, publish: FeatureJson['publish'], others: readonly FeatureJson[] = [], positionKind: unknown = 'lead') =>
        journaledWorld(on, {
          status: statusOver([leadFeature(publish), ...others], { [SESSION_ID]: LEAD }),
          position: stream => (stream === LEAD ? leadPosition(stream, publish, positionKind) : { ...EXAMPLE_POSITION, stream }),
          branch: () => 'main',
        })
      const USER_GO: FeatureJson['publish'] = { kind: 'authorized', by: 'gate-decision', seq: 60, at: '2026-12-13T10:00:00+00:00' }
      const FALLBACKS = ['git push', 'git push origin v1', 'git push --tags', 'git push origin --delete feature/x', 'gh pr create --fill']

      for (const command of FALLBACKS) {
        test(`SC-001: ${JSON.stringify(command)} in a session bound to a lead stream with a user go: one dialog, Refuse and Let it through once only; Refuse denies`, async ($, on) => {
          engineWorld(on)
          const { runs } = leadWorld(on, USER_GO)
          const { asked, offered } = gateWorld(on)
          await $.session.start(START)
          const verdict = await check($, command)
          expect(offered).toEqual([[REFUSE, ONCE]])
          expect(asked[0]).toContain(`stream ${LEAD}, a lead stream`)
          expect(asked[0]).toContain('A lead stream takes no go')
          expect(verdict.decision).toBe('deny')
          expect(verdict.reason).toContain(`stream ${LEAD}, a lead stream`)
          expect(verdict.reason).not.toContain('review-verdict')
          expect(appendRuns(runs)).toEqual([])
        })
      }

      for (const [name, publish] of [
        ['with a user go', USER_GO],
        ['with no go', { kind: 'held' }],
      ] as const) {
        test(`SC-002: a push of the lead stream's own branch holds ${name}, and the text says "Let it through once" passes this gate only`, async ($, on) => {
          engineWorld(on)
          const { runs } = leadWorld(on, publish)
          const { asked, offered } = gateWorld(on)
          await $.session.start(START)
          const before = runs.length
          const verdict = await check($, `git push origin ${LEAD}`)
          expect(statusRuns(runs.slice(before)).some(argv => flagValues(argv, 'branch')[0] === LEAD)).toBe(true)
          expect(offered).toEqual([[REFUSE, ONCE]])
          expect(asked[0]).toContain('"Let it through once" passes this gate only: another gate may still hold the command')
          expect(verdict.decision).toBe('deny')
          expect(appendRuns(runs)).toEqual([])
        })
      }

      // SC-003, FR-005: no answer writes on a lead stream
      for (const [name, answer, decision] of [
        ['Refuse', { label: REFUSE }, 'deny'],
        ['Let it through once', { label: ONCE }, 'allow'],
        ['a typed Approve publishing', { label: APPROVE }, 'deny'],
        ['a dismissed dialog', 'dismiss', 'deny'],
      ] as const) {
        test(`SC-003: a lead stream with no go, answered with ${name}: ${decision}, and no append runs`, async ($, on) => {
          engineWorld(on)
          const { runs } = leadWorld(on, { kind: 'held' })
          const { asked } = gateWorld(on, answer)
          await $.session.start(START)
          const verdict = await check($, 'git push')
          expect(asked.length).toBe(1)
          if (decision === 'allow') expect(verdict).toMatchObject(BENEATH)
          else expect(verdict.decision).toBe('deny')
          expect(appendRuns(runs)).toEqual([])
        })
      }

      test('SC-003: a line with a lead hold and an unreviewed work stream, answered Approve publishing: one append, on the work stream', async ($, on) => {
        engineWorld(on)
        const { runs } = leadWorld(on, { kind: 'held' }, [featureOf(WORK)])
        const { offered } = gateWorld(on, { label: APPROVE })
        await $.session.start(START)
        const verdict = await check($, `git push && git push origin ${WORK}`)
        expect(offered).toEqual([[REFUSE, ONCE, APPROVE]])
        expect(verdict).toMatchObject(BENEATH)
        const appends = appendRuns(runs)
        expect(appends.length).toBe(1)
        expect(appends[0]?.slice(2, 5)).toEqual(['append', '--stream', WORK])
        expect(appends.flat()).not.toContain(LEAD)
      })

      // FR-008: a kind the HUD cannot read is a failed read, and a failed read holds
      test('FR-008: a bound position whose kind is "Lead" fails the refresh: the pane names $.kind, and a push holds as a failed read, with no approval', async ($, on) => {
        engineWorld(on)
        const { runs } = leadWorld(on, USER_GO, [], 'Lead')
        const { asked, offered } = gateWorld(on, { label: APPROVE })
        await $.session.start(START)
        const pane = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
        expect(await pane.find({ type: 'Text', text: /\$\.kind/ })).toBeDefined()
        await pane.unmount()
        const verdict = await check($, 'git push')
        expect(offered).toEqual([[REFUSE, ONCE]])
        expect(asked[0]).toContain('$.kind')
        expect(verdict.decision).toBe('deny')
        expect(appendRuns(runs)).toEqual([])
      })

      test('FR-008: a target status entry whose kind is "Lead" holds the push as a failed read naming $.features[0].kind, with no approval', async ($, on) => {
        engineWorld(on)
        const BAD = 'feat/bad-kind'
        const { runs } = journaledWorld(on, {
          status: argv =>
            flagValues(argv, 'session').length === 0 && flagValues(argv, 'branch')[0] === BAD
              ? { features: [kinded(featureOf(BAD, AUTHORIZED), 'Lead')], session_match: null, branch_match: BAD, nested_matches: [] }
              : statusOver([EXAMPLE_FEATURE])(argv),
        })
        const { asked, offered } = gateWorld(on, { label: APPROVE })
        await $.session.start(START)
        const verdict = await check($, `git push origin ${BAD}`)
        expect(offered).toEqual([[REFUSE, ONCE]])
        expect(asked[0]).toContain('$.features[0].kind')
        expect(verdict.decision).toBe('deny')
        expect(appendRuns(runs)).toEqual([])
      })

      test('a work stream whose status entry and position print no kind (a shipgate older than 0.58.0) is a work stream, as in 0.14.1', async ($, on) => {
        engineWorld(on)
        // a key whose value is undefined is not printed: the world answers with JSON.stringify
        const { runs } = journaledWorld(on, {
          status: statusOver([kinded(EXAMPLE_FEATURE, undefined)]),
          position: stream => {
            const doc: Kinded<PositionJson> = { ...EXAMPLE_POSITION, stream, kind: undefined }
            return doc
          },
        })
        const { asked, offered } = gateWorld(on, { label: APPROVE })
        await $.session.start(START)
        expect(await check($, 'git push')).toMatchObject(BENEATH)
        expect(offered).toEqual([[REFUSE, ONCE, APPROVE]])
        expect(asked[0]).toContain('stream feat/example-stream')
        expect(asked[0]).not.toContain('lead stream')
        expect(appendRuns(runs).length).toBe(1)
      })
    })

    // #58 (HUD ADR 0005, amendment B): a stream that records a briefed security pass holds with
    // its own kind; a line held for the skipped built-in run alone offers the user's waiver.
    describe('a briefed security pass (#58, HUD ADR 0005 amendment B)', () => {
      const WAIVE = 'Publish without the built-in review'
      /** A status entry or a position whose held `publish` carries `reason`, as journal.py prints it since shipgate 0.61.0, or any other value. */
      type Reasoned<A> = A & { readonly publish: { readonly kind: 'held'; readonly reason: unknown } }
      const reasonedFeature = (stream: string, reason: unknown): FeatureJson => {
        const entry: Reasoned<FeatureJson> = { ...featureOf(stream), publish: { kind: 'held', reason } }
        return entry
      }
      const reasonedPosition = (stream: string, reason: unknown): PositionJson => {
        const doc: Reasoned<PositionJson> = { ...EXAMPLE_POSITION, stream, publish: { kind: 'held', reason } }
        return doc
      }
      /** The example checkout, its stream held for `reason`, and the other streams beside it held with theirs. */
      const reasonWorld = (on: On, reason: unknown, others: Readonly<Record<string, unknown>> = {}) =>
        journaledWorld(on, {
          status: statusOver([reasonedFeature(EXAMPLE_STREAM, reason), ...Object.entries(others).map(([stream, its]) => (its === null ? featureOf(stream) : reasonedFeature(stream, its)))]),
          position: stream => reasonedPosition(stream, stream === EXAMPLE_STREAM ? reason : (others[stream] ?? reason)),
        })
      /** The payload a waiver records, naming the held commands (FR-016). */
      const waiverOf = (heads: string): Record<string, string> => ({
        gate: 'security-review',
        decision: 'waived',
        raised_by: 'user',
        mode: 'ask',
        source: 'dialog',
        question: `${heads} without the built-in /security-review, from the shipgate-hud publish gate`,
      })

      test('SC-008: the skipped-run hold offers the waiver; it runs one append with the waiver, as a list, with this session\'s id, then passes and refreshes', async ($, on) => {
        engineWorld(on)
        const { runs, cwds, envs } = reasonWorld(on, 'security-review')
        const { asked, offered } = gateWorld(on, { label: WAIVE })
        await $.session.start(START)
        const verdict = await check($, 'git push')
        expect(offered).toEqual([[REFUSE, ONCE, WAIVE]])
        expect(asked[0]).toContain(`"${WAIVE}" records your waiver of the built-in run on stream feat/example-stream;`)
        expect(verdict).toMatchObject(BENEATH)
        const appends = appendRuns(runs)
        expect(appends.length).toBe(1)
        const [append] = appends
        if (append === undefined) throw new Error('no append')
        expect(append[1]?.endsWith('/shipgate/scripts/journal.py')).toBe(true)
        expect(append.slice(2)).toEqual(['append', '--stream=feat/example-stream', '--type', 'gate-decision', '--actor', 'user', '--data', JSON.stringify(waiverOf('git push'))])
        expect(dataOf(append)).toEqual(waiverOf('git push'))
        const at = runs.indexOf(append)
        expect(cwds[at]).toBe(START.cwd)
        expect(envs[at]).toEqual({ CLAUDE_CODE_SESSION_ID: SESSION_ID })
        expect(runs.slice(at + 1).some(argv => argv[0] === 'python3' && argv.includes('status'))).toBe(true)
      })

      test('SC-008: a line on two skipped-run streams: one waiver per stream, in line order', async ($, on) => {
        engineWorld(on)
        const { runs } = reasonWorld(on, 'security-review', { 'feat/a-stream': 'security-review', 'feat/b-stream': 'security-review' })
        gateWorld(on, { label: WAIVE })
        await $.session.start(START)
        expect(await check($, TWO_PUSHES)).toMatchObject(BENEATH)
        const appends = appendRuns(runs)
        expect(appends.map(argv => argv[3])).toEqual(['--stream=feat/a-stream', '--stream=feat/b-stream'])
        expect(appends.map(dataOf)).toEqual([waiverOf('git push'), waiverOf('git push')])
      })

      for (const [name, answer, decision] of [
        ['Refuse', { label: REFUSE }, 'deny'],
        ['Let it through once', { label: ONCE }, 'allow'],
        ['a dismissed dialog', 'dismiss', 'deny'],
        ['a typed Approve publishing', { label: APPROVE }, 'deny'],
      ] as const) {
        test(`SC-008: the skipped-run hold answered with ${name}: ${decision}, and no append runs`, async ($, on) => {
          engineWorld(on)
          const { runs } = reasonWorld(on, 'security-review')
          const { asked } = gateWorld(on, answer)
          await $.session.start(START)
          const verdict = await check($, 'git push')
          expect(asked.length).toBe(1)
          if (decision === 'allow') expect(verdict).toMatchObject(BENEATH)
          else expect(verdict.decision).toBe('deny')
          expect(appendRuns(runs)).toEqual([])
        })
      }

      for (const reason of ['not-ready', 'builtin-finding'] as const) {
        for (const label of [WAIVE, APPROVE]) {
          test(`SC-008: a ${reason} line offers Refuse and Let it through once only; a typed "${label}" denies and runs no append`, async ($, on) => {
            engineWorld(on)
            const { runs } = reasonWorld(on, reason)
            const { asked, offered } = gateWorld(on, { label })
            await $.session.start(START)
            const verdict = await check($, 'git push')
            expect(offered).toEqual([[REFUSE, ONCE]])
            expect(asked[0]).toContain('No waiver applies')
            expect(asked[0]).not.toContain(WAIVE)
            expect(verdict.decision).toBe('deny')
            expect(verdict.reason).toContain('No waiver applies')
            expect(appendRuns(runs)).toEqual([])
          })
        }
      }

      test('SC-008: a skipped-run stream beside a not-ready stream: Refuse and Let it through once only; a typed waiver denies and runs no append', async ($, on) => {
        engineWorld(on)
        const { runs } = reasonWorld(on, 'security-review', { 'feat/a-stream': 'security-review', 'feat/b-stream': 'not-ready' })
        const { offered } = gateWorld(on, { label: WAIVE })
        await $.session.start(START)
        expect((await check($, TWO_PUSHES)).decision).toBe('deny')
        expect(offered).toEqual([[REFUSE, ONCE]])
        expect(appendRuns(runs)).toEqual([])
      })

      test('SC-008: a skipped-run stream beside a stream that lacks review: "Approve publishing" only; it records on the stream that lacks review alone', async ($, on) => {
        engineWorld(on)
        const { runs } = reasonWorld(on, 'security-review', { 'feat/a-stream': 'security-review', 'feat/b-stream': null })
        const { offered } = gateWorld(on, { label: APPROVE })
        await $.session.start(START)
        expect(await check($, TWO_PUSHES)).toMatchObject(BENEATH)
        expect(offered).toEqual([[REFUSE, ONCE, APPROVE]])
        const appends = appendRuns(runs)
        expect(appends.map(argv => argv[argv.indexOf('--stream') + 1])).toEqual(['feat/b-stream'])
        expect(appends.map(dataOf)).toEqual([approvalOf('git push')])
      })

      for (const [name, fault] of [
        ['exits non-zero', exits(exited(1, 'error: the journal is locked'))],
        ['is rejected', rejects('python3 could not start')],
      ] as const) {
        test(`FR-016: a waiver whose append ${name} still lets the line through`, async ($, on) => {
          engineWorld(on)
          const { faulted } = journalFaults(on, argv => (argv[2] === 'append' ? fault : null))
          reasonWorld(on, 'security-review')
          const { asked } = gateWorld(on, { label: WAIVE })
          await $.session.start(START)
          expect(await check($, 'git push')).toMatchObject(BENEATH)
          expect(appendRuns(faulted).length).toBe(1)
          expect(asked.length).toBe(1)
        })
      }

      test('FR-015: a lead stream held for its security review holds with the lead hold; a typed waiver denies and runs no append', async ($, on) => {
        engineWorld(on)
        const LEAD = 'lead/x'
        const leadEntry: FeatureJson & { readonly kind: unknown } = { ...reasonedFeature(LEAD, 'security-review'), kind: 'lead' }
        const leadDoc: PositionJson & { readonly kind: unknown } = { ...reasonedPosition(LEAD, 'security-review'), kind: 'lead' }
        const { runs } = journaledWorld(on, { status: statusOver([leadEntry], { [SESSION_ID]: LEAD }), position: () => leadDoc, branch: () => 'main' })
        const { asked, offered } = gateWorld(on, { label: WAIVE })
        await $.session.start(START)
        const verdict = await check($, 'git push')
        expect(offered).toEqual([[REFUSE, ONCE]])
        expect(asked[0]).toContain(`stream ${LEAD}, a lead stream`)
        expect(asked[0]).not.toContain(WAIVE)
        expect(verdict.decision).toBe('deny')
        expect(appendRuns(runs)).toEqual([])
      })

      test('FR-014: a target whose reason the HUD cannot read holds as a failed read naming $.features[0].publish.reason, with no recording answer', async ($, on) => {
        engineWorld(on)
        const BAD = 'feat/bad-reason'
        const { runs } = journaledWorld(on, {
          status: argv =>
            flagValues(argv, 'session').length === 0 && flagValues(argv, 'branch')[0] === BAD
              ? { features: [reasonedFeature(BAD, 'Security-Review')], session_match: null, branch_match: BAD, nested_matches: [] }
              : statusOver([EXAMPLE_FEATURE])(argv),
        })
        const { asked, offered } = gateWorld(on, { label: WAIVE })
        await $.session.start(START)
        const verdict = await check($, `git push origin ${BAD}`)
        expect(offered).toEqual([[REFUSE, ONCE]])
        expect(asked[0]).toContain('$.features[0].publish.reason')
        expect(verdict.decision).toBe('deny')
        expect(appendRuns(runs)).toEqual([])
      })

      test('FR-020: a stored view of a held stream with no reason keeps the shape tag view-v6 and the 0.14.2 value, and reads back as itself', async ($, on) => {
        const { moveSession } = engineWorld(on)
        const stored: unknown[] = []
        on('state.set', { plugin: 'shipgate-hud', key: 'view' }, async (_$, e, next) => {
          stored.push(e.value)
          // cast: the engine's declared event type re-maps the contract's branded numbers, so the event as received does not type as `next`'s input
          return next(e as never)
        })
        stateWorld(on)
        const { runs } = journaledWorld(on)
        appendWorld(on)
        await $.session.start(START)
        const last = recordOf(stored.at(-1))
        expect(last?.['shape']).toBe('shipgate-hud.view-v6')
        const shown = recordOf(last?.['value'])
        expect(shown?.['kind']).toBe('Bound')
        const publish = recordOf(recordOf(shown?.['position'])?.['publish'])
        expect(publish).toEqual({ kind: 'held' })
        expect(Object.keys(publish ?? {})).toEqual(['kind'])
        // the stored value is read back: an id that moves with no state reset draws it, and runs nothing
        const ran = runs.length
        moveSession('session-b')
        await $.tool.call({ tool: 'Bash', tool_use_id: 'ls-1', command: 'ls' })
        const band = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...BAND })
        expect(await band.find({ type: 'Text', text: /feat\/example-stream/ })).toBeDefined()
        await band.unmount()
        expect(runs.length).toBe(ran)
      })

      test('FR-019: the veto prompt asks for a deviation with kind: veto', async ($, on) => {
        const { submitted } = engineWorld(on)
        journaledWorld(on)
        await $.session.start(START)
        const pane = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
        await pane.press({ key: 'tab-flow' })
        await pane.press({ key: 'veto-29' })
        await pane.unmount()
        const veto = submitted.find(text => text.startsWith('The user pressed Veto'))
        expect(veto).toContain('record a deviation with `kind: veto` once you agree')
      })
    })
  })

  describe('a sidecar newer than this HUD knows', () => {
    const WARNING = '.claude/shipgate.json declares version 3; this HUD knows version 2 and reads only the keys it knows'

    /** The pane's warning line and whether the stream still draws, read once. */
    const paneShows = async ($: Engine): Promise<{ readonly warning: boolean; readonly stream: boolean }> => {
      const pane = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
      const warning = await pane.find({ type: 'Text', text: WARNING })
      const stream = await pane.find({ key: 'tab-flow' })
      await pane.unmount()
      return { warning: warning !== undefined && warning.props.color === 'warning', stream: stream !== undefined }
    }

    test('version 3: one warning line in the pane, and the refresh still runs with the keys the HUD knows; back at version 2 the line goes', async ($, on) => {
      engineWorld(on)
      appendWorld(on)
      let sidecar: unknown = { ...SIDECAR, version: 3 }
      const { runs } = journaledWorld(on, { sidecar: () => sidecar })
      await $.session.start(START)
      expect(positionRuns(runs).length).toBe(1)
      expect(await paneShows($)).toEqual({ warning: true, stream: true })
      sidecar = { ...SIDECAR, version: 2 }
      await refreshByAppend($)
      expect(await paneShows($)).toEqual({ warning: false, stream: true })
    })

    test('version 2, the version shipgate writes: no warning line, and the stream draws', async ($, on) => {
      engineWorld(on)
      const { runs } = journaledWorld(on, { sidecar: () => ({ ...SIDECAR, version: 2 }) })
      await $.session.start(START)
      expect(positionRuns(runs).length).toBe(1)
      expect(await paneShows($)).toEqual({ warning: false, stream: true })
      const pane = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
      expect(await pane.find({ type: 'Text', text: /declares version/ })).toBeUndefined()
      await pane.unmount()
    })

    test('F15: a refresh that finds no journal.py still reads the sidecar: version 3 warns, and a version-2 sidecar clears the warning', async ($, on) => {
      engineWorld(on)
      let sidecar: unknown = { ...SIDECAR, version: 3 }
      // no journal.py anywhere the HUD looks
      on('fs.exists', { path: /\/journal\.py$/ }, async () => ({ value: false }))
      journaledWorld(on, { sidecar: () => sidecar })
      /** The pane: the journal.py notice, and whether the sidecar warning sits above it. */
      const shown = async (): Promise<{ readonly noScript: boolean; readonly warning: boolean }> => {
        const pane = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
        const noScript = (await pane.find({ type: 'Text', text: /cannot find shipgate\/scripts\/journal\.py/ })) !== undefined
        const warning = (await pane.find({ type: 'Text', text: WARNING })) !== undefined
        await pane.unmount()
        return { noScript, warning }
      }
      await $.session.start(START)
      expect(await shown()).toEqual({ noScript: true, warning: true })
      sidecar = { ...SIDECAR, version: 2 }
      await $.command.run(HUD_COMMAND)
      expect(await shown()).toEqual({ noScript: true, warning: false })
    })

    test('a version that is no integer above 2 draws no warning', async ($, on) => {
      engineWorld(on)
      journaledWorld(on, { sidecar: () => ({ ...SIDECAR, version: '3' }) })
      await $.session.start(START)
      expect(await paneShows($)).toEqual({ warning: false, stream: true })
    })
  })

  describe('a sidecar that declares no journal ("db": null, shipgate ADR 0028 J2)', () => {
    // pins of today's sidecar read (`readSidecar`) and the view for a found sidecar: they hold before and after J2

    test('pin: a project with no sidecar reads no file and runs no process: at start, on /hud, on a push, a tool call and a prompt', async ($, on) => {
      engineWorld(on)
      const reads: string[] = []
      on('fs.read', async (_$, e) => {
        reads.push(e.path)
        return { deny: `no such file: ${e.path}` }
      })
      on('tool.check', { tool: 'Bash' }, async () => ({ decision: 'allow' as const, reason: 'beneath' }))
      const { runs } = bareWorld(on)
      appendWorld(on)
      await $.session.start(START)
      await $.command.run(HUD_COMMAND)
      expect(await $.tool.check({ tool: 'Bash', input: { command: 'git push' } })).toMatchObject({ decision: 'allow', reason: 'beneath' })
      await refreshByAppend($)
      await $.prompt.submit({ text: 'go on', origin: { kind: 'composer' }, wait: false })
      expect(reads).toEqual([])
      expect(runs).toEqual([])
    })

    test('pin: a found sidecar is read at the project root, once per refresh, and the stream draws', async ($, on) => {
      engineWorld(on)
      appendWorld(on)
      const { reads } = journaledWorld(on)
      const sidecarReads = (): string[] => reads.filter(path => path.endsWith('/.claude/shipgate.json'))
      await $.session.start(START)
      expect(sidecarReads().length).toBeGreaterThan(0)
      expect(sidecarReads().every(path => path === ROOT_SIDECAR)).toBe(true)
      const before = sidecarReads().length
      await refreshByAppend($)
      expect(sidecarReads()).toEqual([...Array(before + 1)].map(() => ROOT_SIDECAR))
      expect(await isOffShown($)).toBe(false)
      const pane = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
      expect(await pane.find({ type: 'Text', text: EXAMPLE_PLAN })).toBeDefined()
      await pane.unmount()
    })

    test('pin: a sidecar that is not JSON keeps the project: journal.py runs, the stream draws, the homes are shipgate\'s defaults', async ($, on) => {
      engineWorld(on)
      on('fs.read', { path: /\/\.claude\/shipgate\.json$/ }, async () => ({ value: '{"db": null,' }))
      const { runs } = journaledWorld(on)
      on('tool.call', { tool: ['Write', 'Edit'] }, async () => ({ result: { filePath: 'x', content: '' } }))
      await $.session.start(START)
      expect(statusRuns(runs).length).toBe(1)
      expect(positionRuns(runs).length).toBe(1)
      const pane = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
      expect(await pane.find({ type: 'Text', text: EXAMPLE_PLAN })).toBeDefined()
      await pane.unmount()
      // shipgate's default home `docs/prd/*.md`: a write there refreshes
      const before = statusRuns(runs).length
      await $.tool.call({ tool: 'Write', tool_use_id: 'w-default', file_path: 'docs/prd/x.md', content: '' })
      expect(statusRuns(runs).length).toBe(before + 1)
    })

    test('pin: a sidecar that cannot be read keeps the project: journal.py runs and the stream draws', async ($, on) => {
      engineWorld(on)
      on('fs.read', { path: /\/\.claude\/shipgate\.json$/ }, async () => ({ deny: 'EACCES: permission denied' }))
      const { runs } = journaledWorld(on)
      await $.session.start(START)
      expect(statusRuns(runs).length).toBe(1)
      expect(await isOffShown($)).toBe(false)
      const pane = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
      expect(await pane.find({ type: 'Text', text: EXAMPLE_PLAN })).toBeDefined()
      await pane.unmount()
    })

    test('"db": null: the Off view, no process runs, no pane opens, and the sidecar is read once', async ($, on) => {
      const { opened } = engineWorld(on)
      const { runs, reads } = journaledWorld(on, { sidecar: () => NO_JOURNAL_SIDECAR })
      await $.session.start(START)
      expect(runs).toEqual([])
      expect(opened).toEqual([])
      expect(reads).toEqual([ROOT_SIDECAR])
      expect(await isOffShown($)).toBe(true)
      const band = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...BAND })
      expect(await band.find({ key: 'open-hud' })).toBeUndefined()
      await band.unmount()
      // /hud opens nothing and runs nothing either, and says why
      const answer = await $.command.run(HUD_COMMAND)
      expect(JSON.stringify(answer)).toContain('declares no journal')
      expect(JSON.stringify(answer)).toContain('/shipgate:setup')
      expect(opened).toEqual([])
      expect(runs).toEqual([])
    })

    test('"db": null: a journal append, a write, a prompt and a tick run nothing and read the sidecar no more', async ($, on) => {
      const { clock } = engineWorld(on)
      const { runs, reads, asked } = journaledWorld(on, { sidecar: () => NO_JOURNAL_SIDECAR })
      appendWorld(on)
      on('tool.call', { tool: ['Write', 'Edit'] }, async () => ({ result: { filePath: 'x', content: '' } }))
      await $.session.start(START)
      const looked = asked.length
      const read = reads.length
      await refreshByAppend($)
      await $.tool.call({ tool: 'Write', tool_use_id: 'w-home', file_path: 'docs/prd/x.md', content: '' })
      await $.prompt.submit({ text: 'go on', origin: { kind: 'composer' }, wait: false })
      await clock.advance(60_000)
      expect(runs).toEqual([])
      expect(asked.length).toBe(looked)
      expect(reads.length).toBe(read)
    })

    test('"db": null in the project root: a session in a subdirectory is Off too; the walk stops there, never at a sidecar above it', async ($, on) => {
      const nested = `${START.cwd}/source/svc`
      const ABOVE = '/tmp/.claude/shipgate.json'
      engineWorld(on, { root: nested })
      const asked: string[] = []
      const sidecarReads: string[] = []
      // a no-journal sidecar in the project root, a journaled one in the directory above it
      on('fs.exists', { path: /\/\.claude\/shipgate\.json$/ }, async (_$, e) => {
        asked.push(e.path)
        return { value: e.path === ROOT_SIDECAR || e.path === ABOVE }
      })
      on('fs.read', { path: /\/\.claude\/shipgate\.json$/ }, async (_$, e) => {
        sidecarReads.push(e.path)
        return { value: JSON.stringify(e.path === ROOT_SIDECAR ? NO_JOURNAL_SIDECAR : SIDECAR) }
      })
      const { runs } = journaledWorld(on)
      await $.session.start({ ...START, cwd: nested })
      expect(asked).toEqual([`${nested}/.claude/shipgate.json`, `${START.cwd}/source/.claude/shipgate.json`, ROOT_SIDECAR])
      expect(sidecarReads).toEqual([ROOT_SIDECAR])
      expect(runs).toEqual([])
      expect(await isOffShown($)).toBe(true)
    })

    test('"db": null with a newer version: Off, and no version warning', async ($, on) => {
      engineWorld(on)
      const { runs } = journaledWorld(on, { sidecar: () => ({ ...NO_JOURNAL_SIDECAR, version: 3 }) })
      await $.session.start(START)
      expect(runs).toEqual([])
      const pane = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
      expect(await pane.find({ type: 'Text', text: 'No shipgate journal found in this project.' })).toBeDefined()
      expect(await pane.find({ type: 'Text', text: /declares version/ })).toBeUndefined()
      await pane.unmount()
    })

    // The pin to shipgate's hooks (fixtures.sidecar.ts, generated from `load_project`): Off exactly
    // where Python read the text as an object and the hooks find no project; every other text keeps
    // today's view, a project whose journal.py runs (an unparsed one shows journal.py's failure).
    describe('every settings text of the table shared with shipgate\'s hooks', () => {
      for (const row of SIDECAR_CASES) {
        const isOff = row.parsed && row.hooks === 'none'
        test(`${row.name}: ${isOff ? 'Off, and no journal.py run' : 'a project: journal.py runs'}`, async ($, on) => {
          engineWorld(on)
          on('fs.read', { path: /\/\.claude\/shipgate\.json$/ }, async () => ({ value: row.text }))
          const { runs } = journaledWorld(on)
          await $.session.start(START)
          expect(await isOffShown($)).toBe(isOff)
          expect(journalRuns(runs).length > 0).toBe(!isOff)
        })
      }
    })
  })

  describe('review board', () => {
    const LAUNCH_ID = 'toolu_01AAAAAAAAAAAAAAAAAAAAAA'
    // the counts' first line at the pane's 100 columns; `unverified 1 · open N` packs onto the next
    const COUNTS = 'found 9 · deduped 7 · candidates 5 · survivors 4 · killed 1 · below floor 2 · refuters 6/5'
    const OTHER_NOTIFICATION = '<task-notification>\n<task-id>b2</task-id>\n<tool-use-id>toolu_other</tool-use-id>\n<status>completed</status>\n<result>{"ok":true}</result>\n</task-notification>'
    const notify = (text: string): PromptSubmitInput => ({ text, origin: { kind: 'task-notification' }, wait: false })

    /** The review atom's shape tag: a stored value is `{ shape, value }`. */
    const REVIEW_SHAPE = 'shipgate-hud.review-v2'

    /**
     * What a capture needs beneath the plugin and nothing more: the surfaces the session draws
     * on, the clock, and the engine's answer to a prompt (each recorded). No session.start: the
     * view stays `Off`, so a return is captured under no stream.
     */
    const captureWorld = (on: On, surfaces: readonly RenderSurface[] = ['terminal']): { submitted: string[] } => {
      const submitted: string[] = []
      mock.clock(on)
      on('session.surfaces', async () => ({ value: surfaces }))
      on('prompt.submit', async (_$, e) => {
        submitted.push(e.text)
        return { text: e.text }
      })
      return { submitted }
    }

    /**
     * The task output file beneath the plugin: `fs.stat` and `fs.read` of any `.output` path are
     * recorded and answered here (the file for a path ending `/tasks/wabc.output`, else ENOENT).
     * Register it before `journaledWorld`, whose catch-all `fs.read` would answer first otherwise.
     */
    const outputWorld = (on: On, text: string = REVIEW_OUTPUT_FILE, size: number = text.length) => {
      const stats: string[] = []
      const reads: string[] = []
      on('fs.stat', { path: /\.output$/ }, async (_$, e) => {
        stats.push(e.path)
        return e.path.endsWith('/tasks/wabc.output') ? { value: { kind: 'file' as const, size, mtimeMs: 0, isLink: false } } : { deny: 'ENOENT' }
      })
      on('fs.read', { path: /\.output$/ }, async (_$, e) => {
        reads.push(e.path)
        return e.path.endsWith('/tasks/wabc.output') ? { value: text } : { deny: 'ENOENT' }
      })
      return { stats, reads }
    }

    /** The Workflow tool beneath the plugin: it launches in the background and names the run. */
    const workflowWorld = (on: On): void => {
      on('tool.call', { tool: 'Workflow' }, async () => ({ result: REVIEW_LAUNCH_RESULT }))
    }

    /**
     * Every value the plugin writes to its `review` atom, recorded beneath it and read through the
     * decoder (the test `$` has no state reader; a write is `{ shape, value }`); `rewrite` changes
     * the raw state that is stored. `last()` is the atom as it now stands; `writes()` counts them.
     */
    const reviewWatch = (on: On, rewrite: (value: unknown) => unknown = v => v) => {
      const values: ReviewState[] = []
      on('state.set', { plugin: 'shipgate-hud', key: 'review' }, async (_$, e, next) => {
        const stored = e.plugin === 'shipgate-hud' && e.key === 'review' ? recordOf(e.value) : null
        const value = stored !== null && stored.shape === REVIEW_SHAPE ? rewrite(stored.value) : null
        if (value !== null) values.push(decodeReviewState(value))
        // cast: a test-kit event passed on, its review value rewritten; the engine's declared event type
        // re-maps the contract's branded numbers, so even the event as received does not type as `next`'s input
        return next((value === null ? e : { ...e, value: { shape: REVIEW_SHAPE, value } }) as never)
      })
      return { last: (): ReviewState | undefined => values.at(-1), writes: (): number => values.length }
    }

    const launchReview = ($: Engine, id: string = LAUNCH_ID, script = "export const meta = { name: 'shipgate-review' }") =>
      $.tool.call({ tool: 'Workflow', tool_use_id: id, script })

    /** The example stream's store key under the example project root (HUD ADR 0011). */
    const STORE_KEY = 'review-board:/tmp/project:feat/example-stream'

    /**
     * Every `$.store.set` (its key and value) and `$.store.delete` (its key) the plugin makes,
     * recorded and passed on. Register it above `mock.store`, which answers them.
     */
    const storeWatch = (on: On) => {
      const sets: { readonly key: string; readonly value: unknown }[] = []
      const deletes: string[] = []
      on('store.set', { key: /^review-board:/ }, async (_$, e, next) => {
        sets.push({ key: e.key, value: e.value })
        return next(e)
      })
      on('store.delete', { key: /^review-board:/ }, async (_$, e, next) => {
        deletes.push(e.key)
        return next(e)
      })
      return { sets, deletes }
    }

    /** The marks of each board a saved entry holds, newest board first; null when the entry does not decode. */
    const savedMarks = (value: unknown): (string | null)[][] | null => {
      const saved = decodeStoredBoards(JSON.parse(JSON.stringify(value)))
      return saved.ok ? saved.value.boards.map(board => board.survivors.map(survivor => survivor.mark)) : null
    }

    /** The example return as round 1 of `stream`, saved under `root` at `savedAt`, as the store gives it back. */
    const savedEntry = (stream: string, savedAt = '2026-10-01T00:00:00Z', root = '/tmp/project'): unknown => {
      const name = must(streamName(stream))
      const at = must(isoTime(savedAt))
      const ret = decodeReviewReturn(REVIEW_RETURN)
      const boards = ret.ok ? [{ ...toReviewBoard(ret.value, null, name, at), round: 1 }] : []
      return JSON.parse(JSON.stringify(encodeStoredBoards(root, name, boards, at)))
    }

    /**
     * The Review tab: its button pressed while another tab is active (the active tab is no
     * button), then the pane mounted again, as the state answered from memory does not draw
     * a mounted pane again.
     */
    const reviewTab = async ($: Engine) => {
      const tabs = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
      if ((await tabs.find({ type: 'Button', key: 'tab-review' })) !== undefined) await tabs.press({ key: 'tab-review' })
      await tabs.unmount()
      return $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
    }

    /** Does the Review tab draw the example board's first card text? */
    const isBoardDrawn = async ($: Engine): Promise<boolean> => {
      const pane = await reviewTab($)
      const card = await pane.find({ type: 'Text', text: /^The handler writes the record before the permission check runs\.$/ })
      await pane.unmount()
      return card !== undefined
    }

    // ── The capture path: a notification in, a stored round out. No bound stream needed. ──

    test('a review return becomes round 1, every survivor unmarked, the newest round open; the prompt passes on unchanged', async ($, on) => {
      const { submitted } = captureWorld(on)
      const watch = reviewWatch(on)
      await $.prompt.submit(notify(REVIEW_NOTIFICATION))
      expect(submitted).toEqual([REVIEW_NOTIFICATION])
      const state = watch.last()
      expect(state?.boards.map(board => `${board.stream ?? '?'}:${board.round}`)).toEqual(['?:1'])
      expect(state?.boards[0]?.runId).toBeNull()
      expect(state?.boards[0]?.survivors.map(s => s.mark)).toEqual([null, null, null, null])
      expect(state?.boards[0]?.survivors.map(s => s.finding.verification)).toEqual(['held', 'refuters-died', 'unverified-cap', 'not-targeted'])
      expect(state?.open).toEqual({ kind: 'newest' })
    })

    test('D12: a return with a junk survivor makes no board, and the prompt passes on unchanged', async ($, on) => {
      const { submitted } = captureWorld(on)
      const watch = reviewWatch(on)
      const junk = notificationOf({ ...REVIEW_RETURN, survivors: [...REVIEW_RETURN.survivors, { severity: 'HIGH' }] })
      await $.prompt.submit(notify(junk))
      expect(submitted).toEqual([junk])
      expect(watch.writes()).toBe(0)
    })

    test('D11: a stored board of another shape is dropped at the read, and the next capture writes only what decodes', async ($, on) => {
      captureWorld(on)
      // the first write lands with its finding in an older build's shape: no `kind`, a text quorum
      let isFirst = true
      const watch = reviewWatch(on, value => {
        if (!isFirst) return value
        isFirst = false
        const state = recordOf(value)
        const board = recordOf(listOf(state?.boards)?.[0])
        const survivor = recordOf(listOf(board?.survivors)?.[0])
        return { ...state, boards: [{ ...board, survivors: [{ ...survivor, finding: { ...recordOf(survivor?.finding), kind: undefined, quorum: '0/2' } }] }] }
      })
      await $.prompt.submit(notify(REVIEW_NOTIFICATION))
      expect(watch.last()?.boards).toEqual([])
      await $.prompt.submit(notify(REVIEW_NOTIFICATION))
      expect(watch.last()?.boards.map(board => board.survivors.length)).toEqual([4])
    })

    test('a noted launch stamps its run id; the same return delivered again replaces its round', async ($, on) => {
      captureWorld(on)
      workflowWorld(on)
      const watch = reviewWatch(on)
      await launchReview($)
      await $.prompt.submit(notify(REVIEW_NOTIFICATION))
      expect(watch.last()?.boards.map(board => `${board.runId}:${board.round}`)).toEqual(['wf_0123abcd-ef0:1'])
      await $.prompt.submit(notify(REVIEW_NOTIFICATION))
      expect(watch.last()?.boards.map(board => `${board.runId}:${board.round}`)).toEqual(['wf_0123abcd-ef0:1'])
    })

    test('F20: a launch by scriptPath alone, to review-workflow.js, is noted: its board carries the result\'s run id', async ($, on) => {
      captureWorld(on)
      workflowWorld(on)
      const watch = reviewWatch(on)
      await $.tool.call({ tool: 'Workflow', tool_use_id: LAUNCH_ID, scriptPath: '/repo/shipgate/skills/review/references/review-workflow.js' })
      await $.prompt.submit(notify(REVIEW_NOTIFICATION))
      expect(watch.last()?.boards.map(board => board.runId)).toEqual(['wf_0123abcd-ef0'])
    })

    test('a launch that is not the review workflow is not noted: its return carries no run id', async ($, on) => {
      captureWorld(on)
      workflowWorld(on)
      const watch = reviewWatch(on)
      await launchReview($, LAUNCH_ID, "export const meta = { name: 'something-else' }")
      await $.prompt.submit(notify(REVIEW_NOTIFICATION))
      expect(watch.last()?.boards[0]?.runId).toBeNull()
    })

    test('an id match alone never makes or replaces a board: the result must be the return', async ($, on) => {
      captureWorld(on)
      workflowWorld(on)
      const watch = reviewWatch(on)
      await $.prompt.submit(notify(REVIEW_NOTIFICATION))
      expect(watch.writes()).toBe(1)
      await launchReview($, 'toolu_other')
      await $.prompt.submit(notify(OTHER_NOTIFICATION))
      expect(watch.writes()).toBe(1) // no write: the old board stands unchanged
    })

    test('a sixth return drops the stream\'s oldest round, and a dropped number is never reused', async ($, on) => {
      captureWorld(on)
      const watch = reviewWatch(on)
      for (let i = 0; i < 6; i += 1) await $.prompt.submit(notify(REVIEW_NOTIFICATION))
      expect(watch.last()?.boards.map(board => board.round)).toEqual([6, 5, 4, 3, 2])
      await $.prompt.submit(notify(REVIEW_NOTIFICATION))
      expect(watch.last()?.boards.map(board => board.round)).toEqual([7, 6, 5, 4, 3])
    })

    test('a return cut in the notification is read whole from the task output file', async ($, on) => {
      const { submitted } = captureWorld(on)
      const { stats, reads } = outputWorld(on)
      const watch = reviewWatch(on)
      await $.prompt.submit(notify(REVIEW_NOTIFICATION_TRUNCATED))
      expect(submitted).toEqual([REVIEW_NOTIFICATION_TRUNCATED]) // passed on unchanged
      expect(stats).toEqual([REVIEW_OUTPUT_PATH])
      expect(reads).toEqual([REVIEW_OUTPUT_PATH])
      expect(watch.last()?.boards[0]?.survivors.length).toBe(4)
    })

    for (const [name, path] of [
      ['a .. segment', '/tmp/project/.claude/tasks/../wabc.output'],
      ['no /tasks/ segment', '/tmp/project/.claude/wabc.output'],
      ['a relative path', 'tasks/wabc.output'],
    ] as const) {
      test(`an output-file path with ${name} is neither stat'ed nor read`, async ($, on) => {
        captureWorld(on)
        const { stats, reads } = outputWorld(on)
        const watch = reviewWatch(on)
        await $.prompt.submit(notify(REVIEW_NOTIFICATION_TRUNCATED.replace(`<output-file>${REVIEW_OUTPUT_PATH}</output-file>`, `<output-file>${path}</output-file>`)))
        expect(stats).toEqual([])
        expect(reads).toEqual([])
        expect(watch.writes()).toBe(0)
      })
    }

    test('an output file whose JSON lacks the return shape makes no board', async ($, on) => {
      captureWorld(on)
      const { reads } = outputWorld(on, JSON.stringify({ summary: 'x', result: { ok: true } }))
      const watch = reviewWatch(on)
      await $.prompt.submit(notify(REVIEW_NOTIFICATION_TRUNCATED))
      expect(reads).toEqual([REVIEW_OUTPUT_PATH])
      expect(watch.writes()).toBe(0)
    })

    test('an output file that does not parse makes no board, and the prompt passes on', async ($, on) => {
      const { submitted } = captureWorld(on)
      outputWorld(on, '{"result": {"survivors": [')
      const watch = reviewWatch(on)
      await $.prompt.submit(notify(REVIEW_NOTIFICATION_TRUNCATED))
      expect(submitted).toEqual([REVIEW_NOTIFICATION_TRUNCATED])
      expect(watch.writes()).toBe(0)
    })

    test('an output file over 4 MiB per stat is not read', async ($, on) => {
      captureWorld(on)
      const { stats, reads } = outputWorld(on, REVIEW_OUTPUT_FILE, 4 * 1024 * 1024 + 1)
      const watch = reviewWatch(on)
      await $.prompt.submit(notify(REVIEW_NOTIFICATION_TRUNCATED))
      expect(stats).toEqual([REVIEW_OUTPUT_PATH])
      expect(reads).toEqual([])
      expect(watch.writes()).toBe(0)
    })

    for (const status of ['killed', 'failed'] as const) {
      test(`a ${status} review run is not captured`, async ($, on) => {
        const { submitted } = captureWorld(on)
        const watch = reviewWatch(on)
        const text = REVIEW_NOTIFICATION.replace('<status>completed</status>', `<status>${status}</status>`)
        await $.prompt.submit(notify(text))
        expect(submitted).toEqual([text])
        expect(watch.writes()).toBe(0)
      })
    }

    test('a session that draws nowhere captures nothing and passes the prompt on', async ($, on) => {
      const { submitted } = captureWorld(on, [])
      const watch = reviewWatch(on)
      await $.prompt.submit(notify(REVIEW_NOTIFICATION))
      expect(submitted).toEqual([REVIEW_NOTIFICATION])
      expect(watch.writes()).toBe(0)
    })

    test('a notification that is no review return passes untouched; the return typed by the person is no notification', async ($, on) => {
      const { submitted } = captureWorld(on)
      const watch = reviewWatch(on)
      await $.prompt.submit(notify(OTHER_NOTIFICATION))
      await $.prompt.submit({ text: REVIEW_NOTIFICATION, origin: { kind: 'composer' }, wait: false })
      expect(submitted).toEqual([OTHER_NOTIFICATION, REVIEW_NOTIFICATION])
      expect(watch.writes()).toBe(0)
    })

    // ── The pane and the band over a bound stream (the journal world of T021–T023). ──

    test('a review launch and its notification fill the board, under the stream and the run', async ($, on) => {
      const { submitted } = engineWorld(on)
      journaledWorld(on)
      const watch = reviewWatch(on)
      workflowWorld(on)
      await $.session.start(START)
      await launchReview($)
      await $.prompt.submit(notify(REVIEW_NOTIFICATION))
      expect(submitted).toEqual([REVIEW_NOTIFICATION]) // passed on unchanged
      const state = watch.last()
      expect(state?.boards[0]?.stream).toBe('feat/example-stream')
      expect(state?.boards[0]?.runId).toBe('wf_0123abcd-ef0')
      expect(state?.boards[0]?.survivors.length).toBe(4)
      const pane = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
      await pane.press({ key: 'tab-review' })
      expect((await pane.find({ type: 'Text', text: ' 4 Review ' }))?.props.inverse).toBe(true)
      expect(await pane.find({ type: 'Text', text: COUNTS })).toBeDefined()
      expect(await pane.find({ type: 'Text', text: '▎ BLOCKER' })).toBeDefined()
      expect(await pane.find({ type: 'Text', text: '95% · held 0/2 · correctness' })).toBeDefined()
      expect(await pane.find({ type: 'Text', text: 'src/api/handler.ts:42' })).toBeDefined()
      expect(await pane.find({ key: 'accept-0' })).toBeDefined()
      expect(await pane.find({ key: 'kill-3' })).toBeDefined()
      // killed and below-floor entries: a dim head, then the location and the summary as on a card
      expect(await pane.find({ type: 'Text', text: 'HIGH · q=2/2' })).toBeDefined()
      expect(await pane.find({ type: 'Text', text: 'src/parse.ts:10' })).toBeDefined()
      expect(await pane.find({ type: 'Text', text: 'HIGH · 40%' })).toBeDefined()
      expect(await pane.find({ type: 'Text', text: 'src/cache/store.ts:77' })).toBeDefined()
      expect(await pane.find({ type: 'Text', text: 'The cache key ignores the locale.' })).toBeDefined()
      await pane.unmount()
      const band = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...BAND })
      expect(await band.find({ type: 'Text', text: /review 4 open/ })).toBeDefined()
      await band.unmount()
    })

    test('an output file that does not parse shows no error in the pane', async ($, on) => {
      engineWorld(on)
      outputWorld(on, '{"result": {"survivors": [')
      journaledWorld(on)
      await $.session.start(START)
      await $.prompt.submit(notify(REVIEW_NOTIFICATION_TRUNCATED))
      const pane = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
      expect(await pane.find({ type: 'Text', text: /shipgate-hud:/ })).toBeUndefined()
      await pane.unmount()
    })

    test('SC-002, HUD ADR 0011: a board captured in the session is drawn again after a reload; after a reset of $.state (/clear) the store restores it, the newest round open', async ($, on) => {
      engineWorld(on)
      const watch = reviewWatch(on)
      const { reset } = stateWorld(on)
      journaledWorld(on)
      mock.store(on)
      await $.session.start(START)
      await $.prompt.submit(notify(REVIEW_NOTIFICATION))
      expect(await isBoardDrawn($)).toBe(true)
      // A reload runs register and session.start again, keeps $.state for the session and
      // starts the module's variables over. The test kit can neither load the module again nor
      // run register again, so the module's variables stay as they are here: the test keeps
      // $.state (no reset) and runs session.start again, which is what the board depends on.
      // The atom already holds the stream's board, so the restore writes nothing.
      const captured = watch.writes()
      await $.session.start(START)
      expect(watch.writes()).toBe(captured)
      expect(await isBoardDrawn($)).toBe(true)
      // /clear, /resume, /branch: $.state is reset; the detection loads the stream's key back
      reset()
      await $.session.start(START)
      expect(watch.writes()).toBe(captured + 1)
      expect(watch.last()?.open).toEqual({ kind: 'newest' })
      expect(watch.last()?.boards.map(board => roundId(board))).toEqual(['feat/example-stream:1'])
      expect(await isBoardDrawn($)).toBe(true)
    })

    // ── HUD ADR 0011: the board kept in $.store, one key per project root and stream. ──

    test('a capture saves the stream\'s boards under its key, every mark null; a mark saves them again', async ($, on) => {
      engineWorld(on)
      journaledWorld(on)
      const store = storeWatch(on)
      const gets: string[] = []
      on('store.get', { key: /^review-board:/ }, async (_$, e, next) => {
        gets.push(e.key)
        return next(e)
      })
      mock.store(on)
      await $.session.start(START)
      expect(store.sets).toEqual([])
      gets.length = 0
      await $.prompt.submit(notify(REVIEW_NOTIFICATION))
      expect(store.sets.map(set => set.key)).toEqual([STORE_KEY])
      expect(recordOf(store.sets[0]?.value)?.shape).toBe('shipgate-hud.review-board-v1')
      expect(recordOf(store.sets[0]?.value)?.root).toBe('/tmp/project')
      expect(savedMarks(store.sets[0]?.value)).toEqual([[null, null, null, null]])
      // the atom held no board of the stream, so the capture read the stream's own key for its
      // history first; with fewer than 20 board keys the save reads nothing more (no cut)
      expect(gets).toEqual([STORE_KEY])
      gets.length = 0
      const pane = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
      await pane.press({ key: 'tab-review' })
      await pane.press({ key: 'accept-0' })
      await pane.unmount()
      expect(store.sets.map(set => set.key)).toEqual([STORE_KEY, STORE_KEY])
      expect(savedMarks(store.sets[1]?.value)).toEqual([['accepted', null, null, null]])
      expect(gets).toEqual([])
      expect(store.deletes).toEqual([])
    })

    test('a return that lands after /clear and before the re-detection goes on top of the stored rounds, never over them', async ($, on) => {
      engineWorld(on)
      const watch = reviewWatch(on)
      const { reset } = stateWorld(on)
      journaledWorld(on)
      workflowWorld(on)
      const store = storeWatch(on)
      mock.store(on)
      await $.session.start(START)
      await $.prompt.submit(notify(REVIEW_NOTIFICATION)) // round 1, no run id
      // a second review launched before /clear: noted with the stream it launched on
      await launchReview($, 'toolu_second')
      reset() // $.state reset; no session.start, no classic.SessionStart, no detection yet
      await $.prompt.submit(notify(notificationOf(REVIEW_RETURN, 'toolu_second')))
      expect(savedMarks(store.sets.at(-1)?.value)?.length).toBe(2)
      const saved = decodeStoredBoards(JSON.parse(JSON.stringify(store.sets.at(-1)?.value)))
      expect(saved.ok ? saved.value.boards.map(board => board.round) : null).toEqual([2, 1])
      expect(watch.last()?.boards.map(board => roundId(board))).toEqual(['feat/example-stream:2', 'feat/example-stream:1'])
    })

    test('FR-011: after a session change with no classic.SessionStart, the next typed prompt detects again and restores the board', async ($, on) => {
      const { moveSession, clock } = engineWorld(on)
      const { reset } = stateWorld(on)
      journaledWorld(on)
      mock.store(on)
      await $.session.start(START)
      await $.prompt.submit(notify(REVIEW_NOTIFICATION))
      moveSession('session-b')
      reset()
      expect(await isBoardDrawn($)).toBe(false)
      await $.prompt.submit({ text: 'go on', origin: { kind: 'composer' }, wait: false })
      await clock.settle()
      expect(await isBoardDrawn($)).toBe(true)
    })

    test('a board captured under no stream is not saved', async ($, on) => {
      engineWorld(on)
      journaledWorld(on, { branch: () => 'main' })
      const store = storeWatch(on)
      const watch = reviewWatch(on)
      mock.store(on)
      await $.session.start(START)
      await $.prompt.submit(notify(REVIEW_NOTIFICATION))
      expect(watch.last()?.boards.map(board => board.stream)).toEqual([null])
      expect(store.sets).toEqual([])
    })

    test('a project with no sidecar runs no store call: not at start, not after /clear, not on a capture', async ($, on) => {
      engineWorld(on)
      on('classic.SessionStart', async () => ({}))
      bareWorld(on)
      const calls: string[] = []
      on('store.get', async (_$, e) => {
        calls.push(`get ${e.key}`)
        return { value: undefined }
      })
      on('store.set', async (_$, e) => {
        calls.push(`set ${e.key}`)
        return { value: undefined }
      })
      on('store.delete', async (_$, e) => {
        calls.push(`delete ${e.key}`)
        return { value: undefined }
      })
      on('store.keys', async () => {
        calls.push('keys')
        return { value: [] }
      })
      await $.session.start(START)
      await $.classic.SessionStart({ source: 'clear' })
      await $.prompt.submit(notify(REVIEW_NOTIFICATION))
      expect(calls).toEqual([])
    })

    test('after /clear (classic.SessionStart) moves the session and resets $.state, the board is restored', async ($, on) => {
      const { moveSession } = engineWorld(on)
      const { reset } = stateWorld(on)
      on('classic.SessionStart', async () => ({}))
      journaledWorld(on)
      mock.store(on)
      await $.session.start(START)
      await $.prompt.submit(notify(REVIEW_NOTIFICATION))
      moveSession('session-b')
      reset()
      expect(await isBoardDrawn($)).toBe(false)
      await $.classic.SessionStart({ source: 'clear' })
      expect(await isBoardDrawn($)).toBe(true)
    })

    test('a key saved for another stream, or under another project root, is never loaded nor deleted', async ($, on) => {
      engineWorld(on)
      journaledWorld(on)
      const store = storeWatch(on)
      const watch = reviewWatch(on)
      mock.store(on, {
        'review-board:/tmp/project:feat/other-stream': savedEntry('feat/other-stream'),
        // the example stream's key holding another root's entry
        [STORE_KEY]: savedEntry(EXAMPLE_STREAM, '2026-10-01T00:00:00Z', '/tmp/elsewhere'),
      })
      await $.session.start(START)
      expect(watch.writes()).toBe(0)
      expect(await isBoardDrawn($)).toBe(false)
      expect(store.deletes).toEqual([])
      expect(store.sets).toEqual([])
    })

    test('a completed stream\'s key is deleted and no board is loaded; the pane draws no error', async ($, on) => {
      engineWorld(on)
      journaledWorld(on, { position: stream => ({ ...EXAMPLE_POSITION, stream, lifecycle: 'terminal' }) })
      const store = storeWatch(on)
      const watch = reviewWatch(on)
      mock.store(on, { [STORE_KEY]: savedEntry(EXAMPLE_STREAM) })
      await $.session.start(START)
      expect(store.deletes).toEqual([STORE_KEY])
      expect(watch.writes()).toBe(0)
      expect(await isBoardDrawn($)).toBe(false)
      const pane = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
      expect(await pane.find({ type: 'Text', text: /shipgate-hud:/ })).toBeUndefined()
      await pane.unmount()
    })

    test('a dormant stream\'s key is restored: the flow can resume', async ($, on) => {
      engineWorld(on)
      journaledWorld(on, { position: stream => ({ ...EXAMPLE_POSITION, stream, lifecycle: 'dormant' }) })
      const store = storeWatch(on)
      mock.store(on, { [STORE_KEY]: savedEntry(EXAMPLE_STREAM) })
      await $.session.start(START)
      expect(store.deletes).toEqual([])
      expect(await isBoardDrawn($)).toBe(true)
    })

    test('the store keeps the newest 20 streams: a save past them deletes the oldest by savedAt; a value that does not decode is left alone', async ($, on) => {
      engineWorld(on)
      journaledWorld(on)
      const store = storeWatch(on)
      // 20 streams saved before the clock's time (0: 1970-01-01), out of order: feat/s07 is the oldest
      const seeded: Record<string, unknown> = Object.fromEntries(
        Array.from({ length: 20 }, (_, i) => {
          const name = `feat/s${String(i + 1).padStart(2, '0')}`
          const second = i === 6 ? 0 : i + 10
          return [`review-board:/tmp/project:${name}`, savedEntry(name, `1969-12-31T23:59:${String(second).padStart(2, '0')}Z`)]
        }),
      )
      const JUNK = 'review-board:/tmp/project:feat/junk'
      mock.store(on, { ...seeded, [JUNK]: { shape: 'another' }, other: 1 })
      await $.session.start(START)
      await $.prompt.submit(notify(REVIEW_NOTIFICATION))
      expect(store.sets.map(set => set.key)).toEqual([STORE_KEY])
      expect(store.deletes).toEqual(['review-board:/tmp/project:feat/s07'])
      const left = [...Object.keys(seeded), STORE_KEY].filter(key => !store.deletes.includes(key))
      expect(left.length).toBe(20)
      expect(left).toContain(STORE_KEY)
    })

    test('a store that refuses every read and write: the capture draws in the session; after a reset the verdict-only round draws, with no error', async ($, on) => {
      engineWorld(on)
      const { reset } = stateWorld(on)
      journaledWorld(on)
      on('store.get', { key: /^review-board:/ }, async () => ({ deny: 'disk' }))
      on('store.set', { key: /^review-board:/ }, async () => ({ deny: 'disk' }))
      mock.store(on)
      await $.session.start(START)
      await $.prompt.submit(notify(REVIEW_NOTIFICATION))
      expect(await isBoardDrawn($)).toBe(true)
      reset()
      await $.session.start(START)
      expect(await isBoardDrawn($)).toBe(false)
      const pane = await reviewTab($)
      expect(await pane.find({ type: 'Text', text: /^No review captured for feat\/example-stream yet/ })).toBeDefined()
      expect(await pane.find({ type: 'Text', text: /shipgate-hud:/ })).toBeUndefined()
      await pane.unmount()
    })

    test('two returns are two rounds: the newest open, the older folded behind its summary; a press swaps them', async ($, on) => {
      engineWorld(on)
      journaledWorld(on)
      await $.session.start(START)
      await $.prompt.submit(notify(REVIEW_NOTIFICATION))
      await $.prompt.submit(notify(REVIEW_NOTIFICATION))
      const pane = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
      await pane.press({ key: 'tab-review' })
      expect(await pane.find({ type: 'Button', text: /^▾ round 2 · run \? · \d\d:\d\d$/ })).toBeDefined()
      expect((await pane.find({ key: 'round-feat/example-stream:1' }))?.props.label).toMatch(/^▸ round 1 · run \? · \d\d:\d\d · 4 survivors$/)
      // the open round's header is a button too, with the open chevron
      expect((await pane.find({ key: 'round-feat/example-stream:2' }))?.props.label).toMatch(/^▾ round 2 · /)
      await pane.press({ key: 'round-feat/example-stream:1' })
      expect(await pane.find({ type: 'Button', text: /^▾ round 1 · / })).toBeDefined()
      expect((await pane.find({ key: 'round-feat/example-stream:2' }))?.props.label).toMatch(/^▸ round 2 · /)
      // one board drawn, and the criteria once, after the rounds
      expect((await pane.findAll({ type: 'Text', text: COUNTS })).length).toBe(1)
      expect((await pane.findAll({ type: 'Text', text: 'SUCCESS CRITERIA' })).length).toBe(1)
      await pane.unmount()
    })

    test('the open round\'s header folds it: the body goes, the criteria stay; a second press opens it', async ($, on) => {
      engineWorld(on)
      journaledWorld(on)
      const watch = reviewWatch(on)
      await $.session.start(START)
      await $.prompt.submit(notify(REVIEW_NOTIFICATION))
      const pane = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
      await pane.press({ key: 'tab-review' })
      const header = await pane.find({ key: 'round-feat/example-stream:1' })
      expect(header?.props.label).toMatch(/^▾ round 1 · /)
      expect(header?.props.plain).toBeFalsy()
      await pane.press({ key: 'round-feat/example-stream:1' })
      expect(watch.last()?.open).toEqual({ kind: 'folded' })
      expect((await pane.find({ key: 'round-feat/example-stream:1' }))?.props.label).toMatch(/^▸ round 1 · .* · 4 survivors$/)
      expect(await pane.find({ type: 'Text', text: COUNTS })).toBeUndefined()
      expect(await pane.find({ type: 'Text', text: '▎ BLOCKER' })).toBeUndefined()
      expect(await pane.find({ type: 'Text', text: 'SUCCESS CRITERIA' })).toBeDefined()
      expect(await pane.find({ key: 'sc-SC-001' })).toBeDefined()
      await pane.press({ key: 'round-feat/example-stream:1' })
      expect(watch.last()?.open).toEqual({ kind: 'round', id: 'feat/example-stream:1' })
      expect(await pane.find({ type: 'Text', text: COUNTS })).toBeDefined()
      await pane.unmount()
      // a new return opens the newest round again
      await $.prompt.submit(notify(REVIEW_NOTIFICATION))
      expect(watch.last()?.open).toEqual({ kind: 'newest' })
    })

    test('a mark stays on its round\'s board, and the prompt names the round', async ($, on) => {
      const { prompts } = engineWorld(on)
      journaledWorld(on)
      const watch = reviewWatch(on)
      await $.session.start(START)
      await $.prompt.submit(notify(REVIEW_NOTIFICATION))
      const pane = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
      await pane.press({ key: 'tab-review' })
      await pane.press({ key: 'accept-0' })
      expect(prompts.at(-1)?.text).toContain('finding 1 of 4 in review round 1 (')
      expect(await pane.find({ type: 'Text', text: '✓ accepted' })).toBeDefined()
      await pane.unmount()
      await $.prompt.submit(notify(REVIEW_NOTIFICATION))
      const again = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
      // round 2 opens with its own buttons; round 1's mark is not drawn on it
      expect(await again.find({ type: 'Text', text: '✓ accepted' })).toBeUndefined()
      expect(await again.find({ key: 'accept-0' })).toBeDefined()
      await again.press({ key: 'kill-1' })
      expect(prompts.at(-1)?.text).toContain('finding 2 of 4 in review round 2 (')
      expect(watch.last()?.boards.map(board => board.survivors.map(s => s.mark))).toEqual([
        [null, 'killed', null, null],
        ['accepted', null, null, null],
      ])
      await again.press({ key: 'round-feat/example-stream:1' })
      expect(await again.find({ type: 'Text', text: '✓ accepted' })).toBeDefined()
      expect(await again.find({ type: 'Text', text: '✗ killed' })).toBeUndefined()
      await again.unmount()
    })

    test('the band counts the newest round only', async ($, on) => {
      engineWorld(on)
      journaledWorld(on)
      await $.session.start(START)
      await $.prompt.submit(notify(REVIEW_NOTIFICATION))
      const pane = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
      await pane.press({ key: 'tab-review' })
      await pane.press({ key: 'accept-0' })
      await pane.press({ key: 'kill-1' })
      await pane.unmount()
      const before = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...BAND })
      expect(await before.find({ type: 'Text', text: /review 2 open/ })).toBeDefined()
      await before.unmount()
      await $.prompt.submit(notify(REVIEW_NOTIFICATION))
      const after = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...BAND })
      expect(await after.find({ type: 'Text', text: /review 4 open/ })).toBeDefined()
      await after.unmount()
    })

    test('a round with no stream and a stream\'s round 1 get distinct keys and open on their own', async ($, on) => {
      engineWorld(on)
      appendWorld(on)
      let branch = 'main' // no stream for this session yet
      journaledWorld(on, { branch: () => branch })
      const watch = reviewWatch(on)
      await $.session.start(START)
      await $.prompt.submit(notify(REVIEW_NOTIFICATION)) // round 1 of no stream
      branch = EXAMPLE_STREAM
      await refreshByAppend($)
      await $.prompt.submit(notify(REVIEW_NOTIFICATION)) // round 1 of feat/example-stream
      expect(watch.last()?.boards.map(board => `${board.stream ?? '?'}:${board.round}`)).toEqual(['feat/example-stream:1', '?:1'])
      const pane = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
      await pane.press({ key: 'tab-review' })
      expect((await pane.find({ key: 'round-?:1' }))?.props.label).toMatch(/^▸ round 1 · /)
      await pane.press({ key: 'accept-0' }) // on the open round: the stream's
      await pane.press({ key: 'round-?:1' })
      expect((await pane.find({ key: 'round-feat/example-stream:1' }))?.props.label).toMatch(/^▸ round 1 · /)
      // the stream round's mark is not drawn on the stream-less round 1
      expect(await pane.find({ type: 'Text', text: '✓ accepted' })).toBeUndefined()
      expect(watch.last()?.boards.map(board => board.survivors[0]?.mark)).toEqual(['accepted', null])
      await pane.unmount()
    })

    test('a dropped round takes its marks with it', async ($, on) => {
      engineWorld(on)
      journaledWorld(on)
      const watch = reviewWatch(on)
      await $.session.start(START)
      await $.prompt.submit(notify(REVIEW_NOTIFICATION))
      const pane = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
      await pane.press({ key: 'tab-review' })
      await pane.press({ key: 'accept-0' })
      await pane.unmount()
      expect(watch.last()?.boards[0]?.survivors[0]?.mark).toBe('accepted')
      for (let i = 0; i < 5; i += 1) await $.prompt.submit(notify(REVIEW_NOTIFICATION))
      expect(watch.last()?.boards.map(board => board.round)).toEqual([6, 5, 4, 3, 2])
      expect(watch.last()?.boards.flatMap(board => board.survivors.map(s => s.mark)).filter(mark => mark !== null)).toEqual([])
    })

    test('a tick made before a newer verdict no longer hides that verdict\'s unmet', async ($, on) => {
      engineWorld(on)
      appendWorld(on)
      let verdict: PositionJson['verdict'] = null
      journaledWorld(on, { position: stream => ({ ...EXAMPLE_POSITION, stream, verdict }) })
      await $.session.start(START)
      const pane = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
      await pane.press({ key: 'tab-review' })
      await pane.press({ key: 'sc-SC-001' })
      expect((await pane.find({ key: 'sc-SC-001' }))?.props.label).toBe('☑')
      await pane.unmount()
      // the journal records a newer verdict: `position --json` names it
      verdict = { seq: 60, at: '2026-10-01T11:00:00+00:00', verdict: 'not-ready', criteria: { 'SC-001': 'unmet' }, dispositions: {}, note: null, round: 1 }
      await refreshByAppend($)
      const again = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
      expect((await again.find({ key: 'sc-SC-001' }))?.props.label).toBe('☒')
      // a press now is made against the new verdict
      await again.press({ key: 'sc-SC-001' })
      expect((await again.find({ key: 'sc-SC-001' }))?.props.label).toBe('☑')
      await again.unmount()
    })

    test('an aborted run: a warning under the counts, and the band says review aborted', async ($, on) => {
      engineWorld(on)
      journaledWorld(on)
      await $.session.start(START)
      await $.prompt.submit(notify(notificationOf(REVIEW_RETURN_ABORTED)))
      const pane = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
      await pane.press({ key: 'tab-review' })
      expect((await pane.find({ type: 'Text', text: 'review aborted: no lens finder returned' }))?.props.color).toBe('warning')
      await pane.unmount()
      const band = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...BAND })
      expect(await band.find({ type: 'Text', text: /review aborted/ })).toBeDefined()
      expect(await band.find({ type: 'Text', text: /review \d+ open/ })).toBeUndefined()
      await band.unmount()
    })

    test('the board draws its run id and capture time; run ? without a noted launch', async ($, on) => {
      engineWorld(on)
      journaledWorld(on)
      workflowWorld(on)
      await $.session.start(START)
      await $.prompt.submit(notify(REVIEW_NOTIFICATION))
      const pane = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
      await pane.press({ key: 'tab-review' })
      expect(await pane.find({ type: 'Button', text: /^▾ round 1 · run \? · \d\d:\d\d$/ })).toBeDefined()
      await pane.unmount()
      await launchReview($)
      await $.prompt.submit(notify(REVIEW_NOTIFICATION))
      const again = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
      // the tab chosen stays chosen
      expect(await again.find({ type: 'Button', text: /^▾ round 2 · run wf_0123abcd-ef0 · \d\d:\d\d$/ })).toBeDefined()
      await again.unmount()
    })

    test('a return lands under the stream its launch ran on, not the one shown when it arrives', async ($, on) => {
      engineWorld(on)
      appendWorld(on)
      let branch = EXAMPLE_STREAM
      journaledWorld(on, { status: statusOver([EXAMPLE_FEATURE, featureOf('feature/example-stream')]), branch: () => branch })
      const watch = reviewWatch(on)
      workflowWorld(on)
      await $.session.start(START)
      await launchReview($) // on feat/example-stream
      branch = 'feature/example-stream' // the session moves to feature/example-stream
      await refreshByAppend($) // a journal append refreshes the position; $.state is kept
      await $.prompt.submit(notify(REVIEW_NOTIFICATION))
      expect(watch.last()?.boards[0]?.stream).toBe('feat/example-stream')
      const pane = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
      await pane.press({ key: 'tab-review' })
      expect(await pane.find({ type: 'Text', text: 'No review captured for feature/example-stream yet (phase implement).' })).toBeDefined()
      await pane.unmount()
    })

    test('a notification that is no review return leaves the board empty and the tab says so', async ($, on) => {
      const { submitted, prompts } = engineWorld(on)
      journaledWorld(on)
      const watch = reviewWatch(on)
      await $.session.start(START)
      await $.prompt.submit(notify(OTHER_NOTIFICATION))
      expect(submitted).toEqual([OTHER_NOTIFICATION])
      expect(recordOf(prompts[0]?.['origin'])?.['kind']).toBe('task-notification')
      expect(watch.writes()).toBe(0)
      const pane = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
      await pane.press({ key: 'tab-review' })
      expect(await pane.find({ type: 'Text', text: 'No review captured for feat/example-stream yet (phase implement).' })).toBeDefined()
      await pane.unmount()
    })

    test('Accept and Kill submit the named plain prompt, without asUser, and mark the card', async ($, on) => {
      const { prompts } = engineWorld(on)
      journaledWorld(on)
      const watch = reviewWatch(on)
      await $.session.start(START)
      await $.prompt.submit(notify(REVIEW_NOTIFICATION))
      const board = watch.last()?.boards[0]
      if (board === undefined) throw new Error('no board captured')
      const pane = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
      await pane.press({ key: 'tab-review' })
      const before = prompts.length
      await pane.press({ key: 'accept-0' })
      expect(prompts.length).toBe(before + 1)
      const accepted = prompts[before]
      expect(accepted?.text).toBe(findingPrompt('accepted', 0, board))
      expect(accepted?.asUser).toBeUndefined()
      expect(accepted?.text).toContain('finding 1 of 4 in review round 1 (BLOCKER, src/api/handler.ts:42, lens correctness)')
      expect(accepted?.text).not.toContain('permission check')
      expect(await pane.find({ type: 'Text', text: '✓ accepted' })).toBeDefined()
      expect(await pane.find({ key: 'accept-0' })).toBeUndefined()
      await pane.press({ key: 'kill-1' })
      const killed = prompts[before + 1]
      expect(killed?.text).toBe(findingPrompt('killed', 1, board))
      expect(killed?.asUser).toBeUndefined()
      expect(await pane.find({ type: 'Text', text: '✗ killed' })).toBeDefined()
      expect(watch.last()?.boards[0]?.survivors.map(s => s.mark)).toEqual(['accepted', 'killed', null, null])
      await pane.unmount()
      const band = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...BAND })
      expect(await band.find({ type: 'Text', text: /review 2 open/ })).toBeDefined()
      await band.unmount()
    })

    test('the PRD criteria list as toggles; a press ticks and unticks', async ($, on) => {
      engineWorld(on)
      journaledWorld(on)
      const watch = reviewWatch(on)
      await $.session.start(START)
      await $.prompt.submit(notify(REVIEW_NOTIFICATION))
      const pane = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
      await pane.press({ key: 'tab-review' })
      expect((await pane.find({ key: 'sc-SC-001' }))?.props.label).toBe('☐')
      expect((await pane.find({ key: 'sc-SC-002' }))?.props.label).toBe('☐')
      await pane.press({ key: 'sc-SC-001' })
      expect((await pane.find({ key: 'sc-SC-001' }))?.props.label).toBe('☑')
      expect(watch.last()?.ticks).toEqual([{ stream: 'feat/example-stream', criterion: 'SC-001', override: { state: 'on', seq: null } }])
      await pane.press({ key: 'sc-SC-001' })
      expect((await pane.find({ key: 'sc-SC-001' }))?.props.label).toBe('☐')
      expect(watch.last()?.ticks).toEqual([])
      await pane.unmount()
    })

    test('a tick holds for its stream only', async ($, on) => {
      engineWorld(on)
      appendWorld(on)
      let branch = EXAMPLE_STREAM
      journaledWorld(on, { status: statusOver([EXAMPLE_FEATURE, featureOf('feature/example-stream')]), branch: () => branch })
      await $.session.start(START)
      const pane = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
      await pane.press({ key: 'tab-review' })
      await pane.press({ key: 'sc-SC-001' })
      expect((await pane.find({ key: 'sc-SC-001' }))?.props.label).toBe('☑')
      await pane.unmount()
      branch = 'feature/example-stream' // another stream, the same PRD
      await refreshByAppend($) // a journal append refreshes the position; $.state is kept
      const other = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
      expect((await other.find({ key: 'sc-SC-001' }))?.props.label).toBe('☐')
      await other.unmount()
    })

    test('a board captured before any stream was known is drawn for the stream shown', async ($, on) => {
      engineWorld(on)
      appendWorld(on)
      let branch = 'main' // no stream for this session yet
      journaledWorld(on, { branch: () => branch })
      const watch = reviewWatch(on)
      await $.session.start(START)
      await $.prompt.submit(notify(REVIEW_NOTIFICATION))
      expect(watch.last()?.boards[0]?.stream).toBeNull()
      branch = EXAMPLE_STREAM
      await refreshByAppend($) // a journal append refreshes the position; $.state is kept
      const pane = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
      await pane.press({ key: 'tab-review' })
      expect(await pane.find({ type: 'Text', text: COUNTS })).toBeDefined()
      await pane.unmount()
    })

    test('a board held for another stream is not drawn, and the band counts nothing', async ($, on) => {
      engineWorld(on)
      journaledWorld(on)
      // the board lands as if another stream had been current when it was captured
      reviewWatch(on, value => {
        const state = recordOf(value)
        return { ...state, boards: (listOf(state?.boards) ?? []).map(board => ({ ...recordOf(board), stream: 'feat/other-stream' })) }
      })
      await $.session.start(START)
      await $.prompt.submit(notify(REVIEW_NOTIFICATION))
      const pane = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
      await pane.press({ key: 'tab-review' })
      expect(await pane.find({ type: 'Text', text: COUNTS })).toBeUndefined()
      expect(await pane.find({ type: 'Text', text: 'No review captured for feat/example-stream yet (phase implement).' })).toBeDefined()
      // the PRD's criteria still list beneath the line
      expect(await pane.find({ key: 'sc-SC-001' })).toBeDefined()
      await pane.unmount()
      const band = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...BAND })
      expect(await band.find({ type: 'Text', text: /review \d+ open/ })).toBeUndefined()
      await band.unmount()
    })
  })

  describe('the context line (#85, HUD ADR 0012; the line under the prompt an alarm since #141, HUD ADR 0013)', () => {
    /** The example journal with shipgate 0.56.0's `settings.handoff`: the cap 500k. */
    const CAPPED = withHandoff(statusOver([EXAMPLE_FEATURE]), 500000)
    const NO_CONTEXT_YET = 'context - · cap 500k'
    const UNDER = 'context 312k · cap 500k'
    const PAST = 'context 612k · past cap 500k'

    /** A journaled session with the cap 500k, started; the engine answers usage from `answer` (no response yet, unless given). */
    const cappedSession = async ($: Engine, on: On, answer: () => SessionUsage | string = () => usageOf(null)) => {
      const engine = engineWorld(on)
      const usage = usageWorld(on, answer)
      const journal = journaledWorld(on, { status: CAPPED })
      appendWorld(on)
      await $.session.start(START)
      return { ...engine, ...usage, ...journal }
    }

    /** The pane's header line as drawn, with its colour; undefined when the pane draws none. */
    const headerOf = async ($: Engine): Promise<{ text: string; color: unknown } | undefined> => {
      const pane = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
      const found = await pane.find({ type: 'Text', text: /^(context |5h |7d |spend )/ })
      await pane.unmount()
      return found === undefined ? undefined : { text: found.text, color: found.props.color }
    }

    test('under the cap a journaled project sets no line under the prompt: the first sync of a module load clears once (a line an earlier version pinned goes), from one plain usage read; the pane header shows context -', async ($, on) => {
      const { statuses, usageReads } = await cappedSession($, on)
      expect(statuses).toEqual([undefined])
      expect(usageReads.length).toBe(1)
      // the plain call: no breakdown asked, so the read costs nothing
      expect(usageReads.every(args => args.breakdown === undefined)).toBe(true)
      expect(await headerOf($)).toEqual({ text: NO_CONTEXT_YET, color: 'text' })
    })

    test('a measure event moves the pane header; past the cap one figure write sets the line under the prompt and the warning header', async ($, on) => {
      const { statuses, measured } = await cappedSession($, on)
      await $.session.measure(measureOf({ tokens: 312345, window: 1000000 }))
      expect(statuses).toEqual([undefined])
      expect(await headerOf($)).toEqual({ text: UNDER, color: 'text' })
      expect(await $.session.measure(measureOf({ tokens: 612000, window: 1000000 }))).toEqual({ changed: ['context'] })
      expect(statuses).toEqual([undefined, PAST])
      expect(measured.length).toBe(2)
      expect(await headerOf($)).toEqual({ text: PAST, color: 'warning' })
      const pane = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
      expect(await pane.find({ type: 'Text', text: EXAMPLE_PLAN })).toBeDefined()
      await pane.unmount()
    })

    test('back under the cap the line is cleared once; the header stays', async ($, on) => {
      const { statuses } = await cappedSession($, on, () => usageOf(612000))
      expect(statuses).toEqual([undefined, PAST])
      await $.session.measure(measureOf({ tokens: 312345, window: 1000000 }))
      await $.session.measure(measureOf({ tokens: 300000, window: 1000000 }))
      expect(statuses).toEqual([undefined, PAST, undefined])
      expect(await headerOf($)).toEqual({ text: 'context 300k · cap 500k', color: 'text' })
    })

    test('an unchanged text is not set again: the same figures, a count that rounds to the same label, a rate-limit event, a refresh, a tick', async ($, on) => {
      const { statuses, clock } = await cappedSession($, on, () => usageOf(612000))
      expect(statuses).toEqual([undefined, PAST])
      await $.session.measure(measureOf({ tokens: 612000, window: 1000000 }))
      await $.session.measure(measureOf({ tokens: 612400, window: 1000000 }))
      await $.session.measure({ context: { tokens: 612400, window: 1000000 }, rateLimits: [], changed: ['rateLimits'] })
      await refreshByAppend($)
      await clock.advance(60_000)
      expect(statuses).toEqual([undefined, PAST])
    })

    for (const [name, status] of [
      ['an older shipgate (no settings.handoff)', statusOver([EXAMPLE_FEATURE])],
      ['the handoff setting off (tokens null)', withHandoff(statusOver([EXAMPLE_FEATURE]), null)],
    ] as const) {
      test(`${name}: no line under the prompt, and a header with no cap part`, async ($, on) => {
        const { statuses } = engineWorld(on)
        usageWorld(on, () => usageOf(612000))
        journaledWorld(on, { status })
        await $.session.start(START)
        expect(statuses).toEqual([undefined])
        expect(await headerOf($)).toEqual({ text: 'context 612k', color: 'text' })
      })
    }

    test('a measure event whose context has no tokens (a compaction) clears the line; the header reads context -', async ($, on) => {
      const { statuses } = await cappedSession($, on, () => usageOf(612000))
      await $.session.measure(measureOf({ window: 1000000 }))
      expect(statuses).toEqual([undefined, PAST, undefined])
      expect(await headerOf($)).toEqual({ text: NO_CONTEXT_YET, color: 'text' })
    })

    test('an unknown extra key in the usage answer or a measure event changes nothing', async ($, on) => {
      const context = { tokens: 612000, window: 1000000, compactAt: 800000 }
      const extra = { ...usageOf(612000), context, newFigure: { deep: [1] } }
      const { statuses } = await cappedSession($, on, () => extra)
      const event = { ...measureOf(context), newUnit: 'x' }
      await $.session.measure(event)
      expect(statuses).toEqual([undefined, PAST])
    })

    test('a status read that fails keeps the last cap; the line comes past it', async ($, on) => {
      let isFailing = false
      const { statuses } = engineWorld(on)
      usageWorld(on, () => usageOf(312345))
      journalFaults(on, argv => (isFailing && argv.includes('status') ? exits(exited(1, 'journal database locked')) : null))
      journaledWorld(on, { status: CAPPED })
      appendWorld(on)
      await $.session.start(START)
      isFailing = true
      await refreshByAppend($)
      await $.session.measure(measureOf({ tokens: 612000, window: 1000000 }))
      expect(statuses).toEqual([undefined, PAST])
    })

    test('a rejected session.usage gives no line, no header and no error; the band and the pane draw as before; a later measure event sets them', async ($, on) => {
      const { statuses } = await cappedSession($, on, () => 'usage unavailable')
      expect(statuses).toEqual([undefined])
      const band = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...BAND })
      expect((await band.find({ type: 'Text', text: /feat\/example-stream/ }))?.text).toContain('implement')
      await band.unmount()
      const pane = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...PANE })
      expect(await pane.find({ type: 'Text', text: EXAMPLE_PLAN })).toBeDefined()
      await pane.unmount()
      expect(await headerOf($)).toBeUndefined()
      await $.session.measure(measureOf({ tokens: 612000, window: 1000000 }))
      expect(statuses).toEqual([undefined, PAST])
    })

    test('a measure event whose figures cannot be stored still passes on, with no error and no line', async ($, on) => {
      // the engine refuses every write of the figures; the usage read is refused too, so none comes before the event
      on('state.set', { key: 'context' }, async () => ({ deny: 'state refused' }))
      const { statuses, measured } = await cappedSession($, on, () => 'usage unavailable')
      expect(await $.session.measure(measureOf({ tokens: 612000, window: 1000000 }))).toEqual({ changed: ['context'] })
      expect(measured.length).toBe(1)
      expect(statuses).toEqual([undefined])
      // only the figures were refused: the view was written, and the band draws the stream
      const band = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...BAND })
      expect(await band.find({ type: 'Text', text: /feat\/example-stream/ })).toBeDefined()
      await band.unmount()
    })

    test('the line is cleared once when the view turns Off, and the figures go with it: back in a project, the line comes from a fresh read', async ($, on) => {
      let sidecar: unknown = SIDECAR
      let usage = usageOf(612000)
      const { statuses } = engineWorld(on)
      const { usageReads } = usageWorld(on, () => usage)
      journaledWorld(on, { status: CAPPED, sidecar: () => sidecar })
      appendWorld(on)
      await $.session.start(START)
      expect(statuses).toEqual([undefined, PAST])
      sidecar = NO_JOURNAL_SIDECAR
      await $.command.run(HUD_COMMAND)
      expect(statuses).toEqual([undefined, PAST, undefined])
      // Off: no second clear, no usage read, a measure event only passes on
      await $.command.run(HUD_COMMAND)
      await refreshByAppend($)
      await $.session.measure(measureOf({ tokens: 700000, window: 1000000 }))
      expect(statuses).toEqual([undefined, PAST, undefined])
      expect(usageReads.length).toBe(1)
      sidecar = SIDECAR
      usage = usageOf(700000)
      await $.command.run(HUD_COMMAND)
      expect(statuses).toEqual([undefined, PAST, undefined, 'context 700k · past cap 500k'])
    })

    test('FR-005: after /clear the line comes from a fresh usage read, never with the old session\'s figures', async ($, on) => {
      let usage = usageOf(612000)
      const { statuses, moveSession } = engineWorld(on)
      const { reset } = stateWorld(on)
      on('classic.SessionStart', async () => ({}))
      const { usageReads } = usageWorld(on, () => usage)
      journaledWorld(on, { status: CAPPED })
      await $.session.start(START)
      expect(statuses).toEqual([undefined, PAST])
      moveSession('session-b')
      reset()
      usage = usageOf(null)
      await $.classic.SessionStart({ source: 'clear' })
      expect(usageReads.length).toBe(2)
      expect(statuses).toEqual([undefined, PAST, undefined])
      expect(await headerOf($)).toEqual({ text: NO_CONTEXT_YET, color: 'text' })
    })

    // FR-010: no line, no figure, no process where there is no journal; a session with no surface shows nothing
    test('a "db": null project: no ui.status, no usage read, no process; a measure event only passes on', async ($, on) => {
      const { statuses, clock } = engineWorld(on)
      const { usageReads, measured } = usageWorld(on, () => usageOf(612000))
      const { runs } = journaledWorld(on, { status: CAPPED, sidecar: () => NO_JOURNAL_SIDECAR })
      appendWorld(on)
      await $.session.start(START)
      await $.command.run(HUD_COMMAND)
      await refreshByAppend($)
      await $.prompt.submit({ text: 'go on', origin: { kind: 'composer' }, wait: false })
      expect(await $.session.measure(measureOf({ tokens: 612000, window: 1000000 }, [{ kind: 'five_hour', percentUsed: 100 }]))).toEqual({ changed: ['context', 'rateLimits'] })
      await clock.advance(60_000)
      expect(statuses).toEqual([])
      expect(usageReads).toEqual([])
      expect(measured.length).toBe(1)
      expect(runs).toEqual([])
    })

    test('a project with no sidecar: no ui.status, no usage read, no process; a measure event only passes on', async ($, on) => {
      const { statuses } = engineWorld(on)
      const { usageReads, measured } = usageWorld(on, () => usageOf(612000))
      const { runs } = bareWorld(on)
      await $.session.start(START)
      await $.session.measure(measureOf({ tokens: 612000, window: 1000000 }))
      expect(statuses).toEqual([])
      expect(usageReads).toEqual([])
      expect(measured.length).toBe(1)
      expect(runs).toEqual([])
    })

    // pin before 0.14.1 drops the model's context window from the line: the no-op path stays a no-op
    for (const [name, world] of [
      ['a project with no sidecar', (on: On) => bareWorld(on)],
      ['a "db": null project', (on: On) => journaledWorld(on, { status: CAPPED, sidecar: () => NO_JOURNAL_SIDECAR })],
    ] as const) {
      test(`pin: ${name} draws no pane header, sets no line under the prompt and runs no process, after a measure event and a tick`, async ($, on) => {
        const { statuses, clock } = engineWorld(on)
        const { usageReads } = usageWorld(on, () => usageOf(612000))
        const { runs } = world(on)
        await $.session.start(START)
        expect(await $.session.measure(measureOf({ tokens: 612000, window: 1000000 }))).toEqual({ changed: ['context'] })
        await clock.advance(60_000)
        expect(await headerOf($)).toBeUndefined()
        expect(statuses).toEqual([])
        expect(usageReads).toEqual([])
        expect(runs).toEqual([])
      })
    }

    test('a session with no surface (claude -p): no ui.status, no usage read; a measure event only passes on', async ($, on) => {
      const { statuses } = engineWorld(on, { surfaces: [] })
      const { usageReads, measured } = usageWorld(on, () => usageOf(612000))
      journaledWorld(on, { status: CAPPED })
      await $.session.start({ ...START, surface: null })
      await $.session.measure(measureOf({ tokens: 612000, window: 1000000 }))
      expect(statuses).toEqual([])
      expect(usageReads).toEqual([])
      expect(measured.length).toBe(1)
    })

    // FR-004 after a compaction: the engine raises no session.measure for one, and the
    // session.compact hook never reaches a user mod, so each clock tick reads the usage again
    describe('at a clock tick', () => {
      test('a compaction with no measure event (the usage answer loses its tokens): the next tick reads the usage once, clears the line, and the header reads context -', async ($, on) => {
        let usage = usageOf(612000)
        const { statuses, usageReads, clock } = await cappedSession($, on, () => usage)
        expect(statuses).toEqual([undefined, PAST])
        usage = usageOf(null)
        await clock.advance(60_000)
        expect(usageReads.length).toBe(2)
        // the plain call: no breakdown asked, so the read costs nothing
        expect(usageReads.every(args => args.breakdown === undefined)).toBe(true)
        expect(statuses).toEqual([undefined, PAST, undefined])
        expect(await headerOf($)).toEqual({ text: NO_CONTEXT_YET, color: 'text' })
      })

      test('unchanged figures: each tick reads the usage once and sets nothing', async ($, on) => {
        const { statuses, usageReads, clock } = await cappedSession($, on, () => usageOf(612000))
        expect(statuses).toEqual([undefined, PAST])
        await clock.advance(60_000)
        expect(usageReads.length).toBe(2)
        await clock.advance(60_000)
        expect(usageReads.length).toBe(3)
        expect(statuses).toEqual([undefined, PAST])
      })

      test('a rejected usage read: the line cleared, no header and no error; the tick still refreshes, and the band draws', async ($, on) => {
        let usage: SessionUsage | string = usageOf(612000)
        const { statuses, usageReads, runs, clock } = await cappedSession($, on, () => usage)
        const before = statusRuns(runs).length
        usage = 'usage unavailable'
        await clock.advance(60_000)
        expect(usageReads.length).toBe(2)
        expect(statusRuns(runs).length).toBe(before + 1)
        expect(statuses).toEqual([undefined, PAST, undefined])
        expect(await headerOf($)).toBeUndefined()
        const band = await $.ui.mount({ plugin: 'shipgate-hud', surface: 'terminal', ...BAND })
        expect((await band.find({ type: 'Text', text: /feat\/example-stream/ }))?.text).toContain('implement')
        await band.unmount()
      })

      test('a tick that runs a due detection (a session change) reads the usage once, at the detection', async ($, on) => {
        const { statuses, moveSession, clock } = engineWorld(on)
        const { reset } = stateWorld(on)
        const { usageReads } = usageWorld(on, () => usageOf(612000))
        journaledWorld(on, { status: CAPPED })
        await $.session.start(START)
        moveSession('session-b')
        reset()
        await clock.advance(60_000)
        expect(usageReads.length).toBe(2)
        expect(statuses.at(-1)).toBe(PAST)
      })

      test('in Off: a tick reads no usage, sets no line and runs no process', async ($, on) => {
        let sidecar: unknown = SIDECAR
        const { statuses, clock } = engineWorld(on)
        const { usageReads } = usageWorld(on, () => usageOf(612000))
        const { runs } = journaledWorld(on, { status: CAPPED, sidecar: () => sidecar })
        await $.session.start(START)
        sidecar = NO_JOURNAL_SIDECAR
        await $.command.run(HUD_COMMAND)
        expect(statuses).toEqual([undefined, PAST, undefined])
        const ran = runs.length
        await clock.advance(60_000)
        expect(usageReads.length).toBe(1)
        expect(statuses).toEqual([undefined, PAST, undefined])
        expect(runs.length).toBe(ran)
      })
    })

    describe('the usage windows (#141, HUD ADR 0013)', () => {
      /** The engine's clock starts at 0: a reset 30 s on, as the pane writes it in the local zone. */
      const RESET_MS = 30_000
      const RESET_TIME = localClock(must(isoTime(new Date(RESET_MS).toISOString())))
      const WINDOWS = [
        { kind: 'seven_day', percentUsed: 15.5, resetsAt: new Date(RESET_MS + 86_400_000).toISOString() },
        { kind: 'five_hour', percentUsed: 62, resetsAt: new Date(RESET_MS).toISOString() },
      ]

      test('a usage read with windows: the pane header shows them after the context part; no line under the prompt', async ($, on) => {
        const { statuses } = await cappedSession($, on, () => usageOf(312345, 1000000, WINDOWS))
        expect(statuses).toEqual([undefined])
        expect(await headerOf($)).toEqual({ text: `${UNDER} · 5h 62% (resets ${RESET_TIME}) · 7d 15%`, color: 'text' })
      })

      test('a measure event that moves a window moves the header; a full window warns in the header and sets no line', async ($, on) => {
        const { statuses } = await cappedSession($, on, () => usageOf(312345))
        expect(await headerOf($)).toEqual({ text: UNDER, color: 'text' })
        await $.session.measure(measureOf({ tokens: 312345, window: 1000000 }, [{ kind: 'five_hour', percentUsed: 63 }]))
        expect(await headerOf($)).toEqual({ text: `${UNDER} · 5h 63%`, color: 'text' })
        await $.session.measure(measureOf({ tokens: 312345, window: 1000000 }, [{ kind: 'five_hour', percentUsed: 100 }]))
        expect(await headerOf($)).toEqual({ text: `${UNDER} · 5h 100%`, color: 'warning' })
        expect(statuses).toEqual([undefined])
      })

      test('a refused header or usage write does not hold the line under the prompt', async ($, on) => {
        on('state.set', { key: ['header', 'usage'] }, async () => ({ deny: 'state refused' }))
        const { statuses } = await cappedSession($, on, () => usageOf(312345, 1000000, WINDOWS))
        await $.session.measure(measureOf({ tokens: 612000, window: 1000000 }, [{ kind: 'five_hour', percentUsed: 70 }]))
        expect(statuses).toEqual([undefined, PAST])
      })

      test('a reset that passes reads 5h - after one tick, with no new reading', async ($, on) => {
        const { usageReads, clock } = await cappedSession($, on, () => usageOf(312345, 1000000, WINDOWS))
        await clock.advance(60_000)
        expect(usageReads.length).toBe(2)
        expect(await headerOf($)).toEqual({ text: `${UNDER} · 5h - · 7d 15%`, color: 'text' })
      })

      test('an empty list: no usage part, never 0%; windows with no context figures show alone', async ($, on) => {
        await cappedSession($, on, () => usageOf(312345))
        expect(await headerOf($)).toEqual({ text: UNDER, color: 'text' })
        // a context with no window gives no context figures
        await $.session.measure({ context: { window: 0 }, rateLimits: [{ kind: 'seven_day', percentUsed: 15 }], changed: ['rateLimits'] })
        expect(await headerOf($)).toEqual({ text: '7d 15%', color: 'text' })
      })

      test('the view turning Off drops the windows: back in a project with no window, the header has no usage part', async ($, on) => {
        let sidecar: unknown = SIDECAR
        let usage: SessionUsage | string = usageOf(312345, 1000000, WINDOWS)
        engineWorld(on)
        usageWorld(on, () => usage)
        journaledWorld(on, { status: CAPPED, sidecar: () => sidecar })
        appendWorld(on)
        await $.session.start(START)
        expect((await headerOf($))?.text).toContain('5h 62%')
        sidecar = NO_JOURNAL_SIDECAR
        await $.command.run(HUD_COMMAND)
        sidecar = SIDECAR
        usage = 'usage unavailable'
        await $.command.run(HUD_COMMAND)
        expect(await headerOf($)).toBeUndefined()
      })
    })
  })
})
