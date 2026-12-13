import { describe, expect, test } from 'claude-code/testing'

import type { EngineInterface, On, ResolveInput } from 'claude-code'
import type { Engine } from 'claude-code/testing'
import { EMPTY_TRACE, MIN_SHIPGATE_VERSION, type PositionDoc, criterionId, decodePosition, eventSeq, isoTime, projectPath, streamName, taskId } from '../hooks/journal'
import { clock, isVetoable, parseAdr, parseReviewNotes, toPosition } from '../hooks/position'
import { EMPTY_REVIEW, decodeReviewReturn, markSurvivor, roundId, toReviewBoard } from '../hooks/review'
import {
  type Actions,
  BAND_BUTTON_ROOM,
  DEFAULT_TAB,
  type PaneState,
  type Ui,
  TAB_VIEW,
  bandLines,
  bandOf,
  boardFor,
  drawnStateOf,
  isStaleFixing,
  openFindings,
  packSegments,
  paneOf,
  bucketsText,
  contextLineOf,
  paneHeaderOf,
  promptLineOf,
  usagePartOf,
  cutHead,
  rankedFileLines,
  reviewCountSegments,
  reviewCounts,
  reviewSegment,
  signalsGapText,
  sidecarVersionText,
  summaryOf,
  summarySegments,
  tokensLabel,
  verdictRoundTitle,
} from '../hooks/views'
import type { ContextFigures, Decision, FoldedDisposition, HandoffCap, HudView, IsoTime, OpenRound, Phase, PhaseMark, Position, ReviewBoard, ReviewRound, ReviewState, StreamName, Task, UsageKind, UsageReading, UsageWindows } from '../types'
import { type Gen, bool, forAll, int, listOf, orNull, pick, stringOf } from './arbitrary'
import { ADR, WORKLOG, WORKLOG_WITH_DIAGRAMS } from './fixtures'
import { POSITION_GOLDEN } from './fixtures.journal'
import { PRD_WITH_CRITERIA, REVIEW_POSITION, REVIEW_RETURN, REVIEW_RETURN_ABORTED, REVIEW_RETURN_CANON, REVIEW_STREAM, REVIEW_WORKLOG, must, withDispositions, withVerdict } from './fixtures.review'
import { PANE } from './world'

// The band and the pane drawn by hooks of the test's own (the plugin under test answers only
// its own Pane id), from a view the test builds out of the golden `position` documents, with
// actions that record each press. A press changes nothing drawn: a test that needs the next
// state draws it.

/** Whose elements the test's own hooks draw, and the Pane instances its pane and band hooks answer. */
const OWN_HOOKS = 'test'
const PANE_DRAW = 'hud-pane'
const BAND_DRAW = 'hud-band'

/** What the band hook draws where the band draws nothing. */
const NO_BAND = 'no band drawn'

/** The test kit's element table for the surface: the declared cast boundary, as uiOf (register.tsx) narrows it. */
const uiOf = ($: EngineInterface, e: ResolveInput): Ui =>
  // cast: the test kit's element table for the surface, as uiOf (register.tsx) narrows it
  $.ui.resolve(e) as unknown as Ui

/** Actions that record each press, in order. */
const recording = (pressed: string[]): Actions => ({
  setTab: tab => pressed.push(`tab ${tab}`),
  openDesign: slug => pressed.push(`design ${slug}`),
  veto: decision => pressed.push(`veto ${decision.seq}`),
  refresh: () => pressed.push('refresh'),
  openPane: () => pressed.push('pane'),
  accept: (id, index) => pressed.push(`accept ${id} ${index}`),
  kill: (id, index) => pressed.push(`kill ${id} ${index}`),
  tick: id => pressed.push(`tick ${id}`),
  openRound: open => pressed.push(`open ${open.kind === 'round' ? open.id : open.kind}`),
})

/** The pane's state as the tests draw it: no tab picked, the first section open, no review, no context figures; the width comes from the mount. */
type DrawnState = Omit<PaneState, 'columns'>
const FRESH: DrawnState = { tab: null, designOpen: null, review: EMPTY_REVIEW, sidecarVersion: null, header: null }

/** Draws `paneOf(view)` beneath the plugin; `pressed` records every action. */
const drawPane = (on: On, view: HudView, state: DrawnState, pressed: string[] = []): void => {
  on('ui.render', { component: 'Pane', requestId: PANE_DRAW }, async ($, e) => paneOf(uiOf($, e), view, { ...state, columns: e.props.bodyColumns }, recording(pressed)))
}

/** Draws `bandOf(view)` beneath the plugin, or NO_BAND where it draws nothing. */
const drawBand = (on: On, view: HudView, review: ReviewState = EMPTY_REVIEW, pressed: string[] = []): void => {
  on('ui.render', { component: 'Pane', requestId: BAND_DRAW }, async ($, e) => {
    const ui = uiOf($, e)
    return bandOf(ui, view, recording(pressed), e.props.bodyColumns, review) ?? ui.Text({ children: NO_BAND })
  })
}

const mountOwn = ($: Engine, requestId: string, surface: 'terminal' | 'desktop' = 'terminal', columns = 100) =>
  $.ui.mount({ plugin: OWN_HOOKS, surface, component: 'Pane', requestId, props: { ...PANE.props, bodyColumns: columns } })

/** A golden position decoded; a thrown error naming the path when it does not decode. */
const docOf = (raw: unknown): PositionDoc => {
  const decoded = decodePosition(raw)
  if (!decoded.ok) throw new Error(`fixture: position does not decode: ${JSON.stringify(decoded.error)}`)
  return decoded.value
}

const pathOf = (raw: string) => must(projectPath(raw))

/** A golden stream's position with its artifacts read: the worklog text (when it has a worklog), the ADR fixture for each ADR it names, the PRD. */
const positionOf = (raw: unknown, worklog: string = WORKLOG): Position => {
  const doc = docOf(raw)
  return toPosition({
    doc,
    worklog: doc.artifacts.worklog === null ? null : { path: doc.artifacts.worklog.path, text: worklog },
    adrs: doc.artifacts.adrs.map(path => parseAdr(path, ADR)),
    prd: doc.artifacts.prd === null ? null : { path: doc.artifacts.prd, text: PRD_WITH_CRITERIA },
  })
}

const bound = (position: Position): HudView => ({ kind: 'Bound', via: 'Branch', position })

const FLOW = positionOf(POSITION_GOLDEN.flow)
const STARTED = positionOf(POSITION_GOLDEN.started)
const NAMED = positionOf(POSITION_GOLDEN.named)
const DONE = positionOf(POSITION_GOLDEN.done)
const DORMANT = positionOf(POSITION_GOLDEN.dormant)

const at = (iso: string): string => clock(must(isoTime(iso)))

describe('views: the band', () => {
  test('the summary: stream, phase, tasks and verify; no veto count (#141, the user: it takes a row)', async () => {
    expect(summaryOf(FLOW)).toBe(`feature/golden-flow · implement · tasks 1/4 · verify fail ${at('2026-10-01T11:54:00+00:00')}`)
    expect(FLOW.decisions.some(isVetoable)).toBe(true)
    expect(summaryOf(NAMED)).toBe(`feature/golden-named · implement · tasks 0/2 · verify pass ${at('2026-10-01T11:38:00+00:00')}`)
    expect(summaryOf(DORMANT)).toBe('feature/golden-dormant · workspace · dormant · no plan · no verify')
  })

  test('the segments end with the open review findings of the stream\'s newest round; the one-line summary leaves them out', async () => {
    const decoded = decodeReviewReturn(REVIEW_RETURN)
    if (!decoded.ok) throw new Error('fixture: the review return does not decode')
    const board = { ...toReviewBoard(decoded.value, null, FLOW.stream, must(isoTime('2026-10-01T11:58:00+00:00'))), round: 1 }
    const review: ReviewState = { ...EMPTY_REVIEW, boards: [board] }
    expect(summarySegments(FLOW, review).at(-1)).toBe('review 4 open')
    expect(summarySegments(FLOW, EMPTY_REVIEW).at(-1)).toBe(`verify fail ${at('2026-10-01T11:54:00+00:00')}`)
    expect(summarySegments(FLOW, review).some(segment => /to veto/.test(segment))).toBe(false)
    expect(summaryOf(FLOW)).not.toContain('review')
  })

  test('segments pack into lines of the given width, never split, never cut unless alone too wide', async () => {
    const segments = ['feat/example-stream', 'implement', 'tasks 2/4', 'verify pass 09:20', '1 to veto']
    expect(packSegments(segments, 120)).toEqual(['feat/example-stream · implement · tasks 2/4 · verify pass 09:20 · 1 to veto'])
    expect(packSegments(segments, 40)).toEqual(['feat/example-stream · implement', 'tasks 2/4 · verify pass 09:20', '1 to veto'])
    expect(packSegments(segments, 10)).toEqual(['feat/exam…', 'implement', 'tasks 2/4', 'verify pa…', '1 to veto'])
    expect(packSegments([], 40)).toEqual([])
  })

  test('the band\'s rows leave the first row room for the hud button', async () => {
    const verify = `verify fail ${at('2026-10-01T11:54:00+00:00')}`
    expect(bandLines(FLOW, EMPTY_REVIEW, 52)).toEqual(['feature/golden-flow · implement', `tasks 1/4 · ${verify}`])
    expect(bandLines(FLOW, EMPTY_REVIEW, 120)).toEqual([`feature/golden-flow · implement · tasks 1/4 · ${verify}`])
  })

  test('a narrow band wraps the summary onto more rows instead of cutting it; h opens the pane', async ($, on) => {
    const pressed: string[] = []
    drawBand(on, bound(FLOW), EMPTY_REVIEW, pressed)
    const ui = await mountOwn($, BAND_DRAW, 'terminal', 52)
    expect((await ui.find({ type: 'Text', text: /feature\/golden-flow/ }))?.text).toBe('feature/golden-flow · implement')
    expect(await ui.find({ type: 'Text', text: /^tasks 1\/4 · verify fail/ })).toBeDefined()
    expect(await ui.find({ type: 'Text', text: /to veto/ })).toBeUndefined()
    expect(await ui.find({ type: 'Text', text: /…/ })).toBeUndefined()
    await ui.press({ key: 'open-hud' })
    expect(pressed).toEqual(['pane'])
    await ui.unmount()
  })

  for (const surface of ['terminal', 'desktop'] as const) {
    test(`${surface}: the band draws the bound stream's summary`, async ($, on) => {
      drawBand(on, bound(FLOW))
      const ui = await mountOwn($, BAND_DRAW, surface, 120)
      expect((await ui.find({ type: 'Text', text: /feature\/golden-flow/ }))?.text).toContain('tasks 1/4')
      expect(await ui.find({ key: 'open-hud' })).toBeDefined()
      await ui.unmount()
    })
  }

  const UNBOUND_VIEWS: readonly (readonly [string, HudView])[] = [
    ['Off', { kind: 'Off' }],
    ['NoJournalScript', { kind: 'NoJournalScript' }],
    ['Unbound', { kind: 'Unbound', nearby: [FLOW.stream] }],
    ['Failed with a stale position', { kind: 'Failed', failure: { kind: 'Truncated' }, stale: FLOW }],
  ]
  for (const [name, view] of UNBOUND_VIEWS) {
    test(`the band draws nothing for ${name}`, async ($, on) => {
      drawBand(on, view)
      const ui = await mountOwn($, BAND_DRAW)
      expect(await ui.find({ type: 'Text', text: NO_BAND })).toBeDefined()
      expect(await ui.find({ key: 'open-hud' })).toBeUndefined()
      await ui.unmount()
    })
  }

  test('Outdated: one notice line that shipgate is older than the minimum and the publish gate is off, beside the hud button', async ($, on) => {
    drawBand(on, { kind: 'Outdated', sign: { kind: 'MissingMarker' } })
    const ui = await mountOwn($, BAND_DRAW, 'terminal', 120)
    const notice = await ui.find({ type: 'Text', text: `shipgate is older than ${MIN_SHIPGATE_VERSION} · publish gate off` })
    expect(notice?.props.color).toBe('warning')
    expect(await ui.find({ key: 'open-hud' })).toBeDefined()
    expect(await ui.find({ type: 'Text', text: NO_BAND })).toBeUndefined()
    await ui.unmount()
  })

  test('Outdated in a narrow band: the notice is cut to the room beside the hud button', async ($, on) => {
    const columns = 30
    drawBand(on, { kind: 'Outdated', sign: { kind: 'UnknownArgument', argument: 'position' } })
    const ui = await mountOwn($, BAND_DRAW, 'terminal', columns)
    const notice = await ui.find({ type: 'Text', text: /^shipgate is older/ })
    expect([...String(notice?.text ?? '')].length).toBeLessThanOrEqual(columns - BAND_BUTTON_ROOM)
    await ui.unmount()
  })
})

// T028: the band-width law over generated bound positions

const PHASE_LIST = ['workspace', 'route-and-map', 'explore', 'clarify', 'design', 'implement', 'review', 'capture'] as const
const GEN_AT = must(isoTime('2026-10-01T11:00:00+00:00'))
/** Stream and title text: ASCII, separators, a two-byte letter and a wide one. */
const TEXT_CHARS = 'abcdefghijklmnopqrstuvwxyz0123456789/-_. é語'
const ALL_TODO: Readonly<Record<Phase, PhaseMark>> = {
  workspace: 'todo',
  'route-and-map': 'todo',
  explore: 'todo',
  clarify: 'todo',
  design: 'todo',
  implement: 'todo',
  review: 'todo',
  capture: 'todo',
}

const decisionGen: Gen<Decision> = rng => ({
  seq: must(eventSeq(int(0, 99999)(rng))),
  gate: orNull(pick(['publish', 'clarify', 'design']))(rng),
  question: null,
  decision: null,
  raisedBy: pick(['user', 'orchestrator'] as const)(rng),
  mode: orNull(pick(['ask', 'executive'] as const))(rng),
  at: GEN_AT,
})

const taskGen: Gen<Task> = rng => {
  const line = { id: must(taskId(`T${int(1, 9999)(rng)}`)), title: orNull(stringOf(TEXT_CHARS, 1, 60))(rng), section: orNull(pick(['Setup', 'Bodies']))(rng) }
  return bool(rng)
    ? { ...line, state: 'failed', lastVerifyAt: GEN_AT }
    : { ...line, state: pick(['done', 'debt', 'open'] as const)(rng), lastVerifyAt: orNull((): IsoTime => GEN_AT)(rng) }
}

const positionGen: Gen<Position> = rng => ({
  stream: must(streamName(stringOf(TEXT_CHARS.replace(' ', ''), 1, 140)(rng))),
  version: int(0, 99999)(rng),
  lifecycle: pick(['live', 'dormant', 'terminal'] as const)(rng),
  current: orNull(rng2 => ({ phase: pick(PHASE_LIST)(rng2), enteredAt: GEN_AT, isImplied: bool(rng2) }))(rng),
  phases: ALL_TODO,
  decisions: listOf(decisionGen, 0, 40)(rng),
  plan: orNull(rng2 => ({ worklog: pathOf('docs/prd/x.worklog.md'), from: pick(['event', 'name'] as const)(rng2), tasks: listOf(taskGen, 0, 300)(rng2) }))(rng),
  lastVerify: orNull(rng2 => ({ outcome: pick(['pass', 'fail'] as const)(rng2), taskIds: [], at: GEN_AT }))(rng),
  design: { adrs: [], sections: [] },
  publish: { kind: 'held' },
  criteria: [],
  lastVerdict: null,
  dispositions: {},
  trace: EMPTY_TRACE,
  reviewNotes: [],
})

interface BandCase {
  readonly position: Position
  readonly review: ReviewState
  readonly columns: number
}

const REVIEWED = decodeReviewReturn(REVIEW_RETURN)

const bandCase: Gen<BandCase> = rng => {
  const position = positionGen(rng)
  const board = REVIEWED.ok && bool(rng) ? [{ ...toReviewBoard(REVIEWED.value, null, position.stream, GEN_AT), round: 1 }] : []
  return { position, review: { ...EMPTY_REVIEW, boards: board }, columns: int(1, 200)(rng) }
}

describe('views: the band-width law', () => {
  test('no band row is wider than the band; the first leaves the hud button its room', async () => {
    forAll(20261020, 500, bandCase, ({ position, review, columns }) => {
      const lines = bandLines(position, review, columns)
      expect(lines.length).toBeGreaterThan(0)
      lines.forEach(line => expect([...line].length).toBeLessThanOrEqual(columns))
      if (columns > BAND_BUTTON_ROOM) expect([...(lines[0] ?? '')].length).toBeLessThanOrEqual(columns - BAND_BUTTON_ROOM)
    })
  })
})

describe('views: the audit defects, drawn from golden documents', () => {
  // D7: a stream that entered no phase is never drawn as `workspace`
  test('D7: no phase entered: the band says so, the pane opens Flow and its header says so, no phase is current', async ($, on) => {
    expect(summaryOf(STARTED)).toBe('feature/golden-started · no phase entered · no plan · no verify')
    drawPane(on, bound(STARTED), FRESH)
    const ui = await mountOwn($, PANE_DRAW)
    expect((await ui.find({ type: 'Text', text: ' 1 Flow ' }))?.props.inverse).toBe(true)
    expect(await ui.find({ type: 'Text', text: /^feature\/golden-started · v1 · \(no phase entered\)$/ })).toBeDefined()
    expect(await ui.find({ type: 'Text', text: 'WS ·' })).toBeDefined()
    expect(await ui.find({ type: 'Text', text: /●/ })).toBeUndefined()
    await ui.unmount()
  })

  // D8: skipped phases are not drawn as done
  test('D8: the timeline marks skipped phases ↷ and a revisited one ↺, both quiet; done ✓ in success', async ($, on) => {
    drawPane(on, bound(FLOW), FRESH)
    const ui = await mountOwn($, PANE_DRAW)
    const done = await ui.find({ type: 'Text', text: 'WS ✓' })
    expect(done?.props.color).toBe('success')
    const skipped = await ui.find({ type: 'Text', text: 'MAP ↷' })
    expect(skipped?.props.dimColor).toBe(true)
    expect(skipped?.props.color).toBeUndefined()
    expect((await ui.find({ type: 'Text', text: 'REV ↺' }))?.props.dimColor).toBe(true)
    expect((await ui.find({ type: 'Text', text: ' IMP ● ' }))?.props.inverse).toBe(true)
    expect((await ui.find({ type: 'Text', text: 'CAP ·' }))?.props.dimColor).toBe(true)
    await ui.unmount()
  })

  test('D8: an implied jump: every phase before it skipped, none done', async ($, on) => {
    drawPane(on, bound(NAMED), FRESH)
    const ui = await mountOwn($, PANE_DRAW)
    for (const label of ['WS', 'MAP', 'EXP', 'CLR', 'DSN']) {
      expect(await ui.find({ type: 'Text', text: `${label} ↷` })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: `${label} ✓` })).toBeUndefined()
    }
    await ui.unmount()
  })

  // D9: the Plan tab lists the tasks exactly as the journal parsed them
  for (const surface of ['terminal', 'desktop'] as const) {
    test(`D9 (${surface}): the Plan tab lists the journal's tasks, a \`*\` bullet among them, each with its state`, async ($, on) => {
      drawPane(on, bound(FLOW), FRESH)
      const ui = await mountOwn($, PANE_DRAW, surface)
      // implement opens on the Plan tab
      expect((await ui.find({ type: 'Text', text: ' 2 Plan ' }))?.props.inverse).toBe(true)
      expect(await ui.find({ type: 'Text', text: '1/4 done · 1 unrecorded · 1 failing' })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: '✓ T001' })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: `pass ${at('2026-10-01T11:50:00+00:00')}` })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: '✗ T002' })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: `fail ${at('2026-10-01T11:54:00+00:00')}` })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: '◐ T003' })).toBeDefined()
      expect((await ui.find({ type: 'Text', text: 'a star bullet' }))?.props.wrap).toBe('wrap')
      expect(await ui.find({ type: 'Text', text: 'ticked, no task-done' })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: '○ T004' })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: '(no title)' })).toBeDefined()
      // the sections head their tasks, once each
      expect(await ui.find({ type: 'Text', text: '  DECLARATIONS' })).toBeDefined()
      expect((await ui.findAll({ type: 'Text', text: '  BODIES' })).length).toBe(1)
      // tasks the worklog text lists but the journal did not parse are not drawn
      expect(await ui.find({ type: 'Text', text: /T010/ })).toBeUndefined()
      await ui.unmount()
    })
  }

  // D10: a finished or dormant stream is never drawn as live
  test('D10: a terminal stream is marked terminal in the band and the pane; a dormant one dormant', async ($, on) => {
    expect(summarySegments(DONE, EMPTY_REVIEW)).toContain('terminal')
    expect(summaryOf(DONE)).toBe('feature/golden-done · workspace · terminal · no plan · no verify')
    expect(summaryOf(FLOW)).not.toMatch(/live|terminal|dormant/)
    drawPane(on, bound(DONE), FRESH)
    const ui = await mountOwn($, PANE_DRAW)
    expect((await ui.find({ type: 'Text', text: /^terminal$/ }))?.props.color).toBe('warning')
    expect(await ui.find({ type: 'Text', text: /^feature\/golden-done · v3 · workspace since \d\d:\d\d · terminal$/ })).toBeDefined()
    await ui.unmount()
  })

  test('D10: a dormant stream is marked dormant in the pane', async ($, on) => {
    drawPane(on, bound(DORMANT), FRESH)
    const ui = await mountOwn($, PANE_DRAW)
    expect((await ui.find({ type: 'Text', text: /^dormant$/ }))?.props.color).toBe('warning')
    await ui.unmount()
  })

  // D13: an ADR the journal classified from a custom home is listed
  test('D13: the Design tab lists an ADR from a custom home', async ($, on) => {
    const custom = 'notes/decisions/0003-golden-custom.md'
    const doc = docOf({ ...POSITION_GOLDEN.flow, artifacts: { ...POSITION_GOLDEN.flow.artifacts, adrs: [custom] } })
    const position = toPosition({ doc, worklog: null, adrs: [parseAdr(pathOf(custom), '---\ntitle: "0003. A custom home"\nstatus: proposed\n---\n')], prd: null })
    drawPane(on, bound(position), { ...FRESH, tab: 'design' })
    const ui = await mountOwn($, PANE_DRAW)
    expect(await ui.find({ type: 'Text', text: /0003\. A custom home/ })).toBeDefined()
    expect(await ui.find({ type: 'Text', text: /proposed/ })).toBeDefined()
    await ui.unmount()
  })
})

describe('views: the pane, by view', () => {
  test('Off: no journal found', async ($, on) => {
    drawPane(on, { kind: 'Off' }, FRESH)
    const ui = await mountOwn($, PANE_DRAW)
    expect(await ui.find({ type: 'Text', text: 'No shipgate journal found in this project.' })).toBeDefined()
    expect(await ui.find({ key: 'tab-flow' })).toBeUndefined()
    await ui.unmount()
  })

  test('NoJournalScript: journal.py not found, naming the journalScript option', async ($, on) => {
    drawPane(on, { kind: 'NoJournalScript' }, FRESH)
    const ui = await mountOwn($, PANE_DRAW)
    expect(await ui.find({ type: 'Text', text: 'shipgate-hud: cannot find shipgate/scripts/journal.py — set the journalScript option.' })).toBeDefined()
    await ui.unmount()
  })

  test('Unbound: this session drives no stream, and the live streams nearby are named', async ($, on) => {
    const nearby = [must(streamName('fix/7-golden-nested')), must(streamName('feature/golden-flow'))]
    drawPane(on, { kind: 'Unbound', nearby }, FRESH)
    const ui = await mountOwn($, PANE_DRAW)
    expect(await ui.find({ type: 'Text', text: 'This session drives no stream.' })).toBeDefined()
    expect(await ui.find({ type: 'Text', text: /2 live streams nearby/ })).toBeDefined()
    expect(await ui.find({ type: 'Text', text: '  fix/7-golden-nested' })).toBeDefined()
    expect(await ui.find({ type: 'Text', text: '  feature/golden-flow' })).toBeDefined()
    expect(await ui.find({ key: 'tab-flow' })).toBeUndefined()
    await ui.unmount()
  })

  test('Unbound with no live stream nearby says that none is live', async ($, on) => {
    drawPane(on, { kind: 'Unbound', nearby: [] }, FRESH)
    const ui = await mountOwn($, PANE_DRAW)
    expect(await ui.find({ type: 'Text', text: 'This session drives no stream.' })).toBeDefined()
    expect(await ui.find({ type: 'Text', text: 'No live stream nearby.' })).toBeDefined()
    await ui.unmount()
  })

  for (const [name, sign, detail] of [
    ['an argument argparse refused', { kind: 'UnknownArgument', argument: 'position' }, 'journal.py does not know position'],
    ['a missing marker', { kind: 'MissingMarker' }, 'journal.py status --json printed no nested_matches key'],
    ['a missing trace', { kind: 'MissingTrace' }, 'journal.py position --json printed no trace key'],
  ] as const) {
    test(`Outdated by ${name}: the minimum version, the gate off, how to update, the sign; no tabs`, async ($, on) => {
      drawPane(on, { kind: 'Outdated', sign }, FRESH)
      const ui = await mountOwn($, PANE_DRAW)
      const warning = await ui.find({ type: 'Text', text: `shipgate-hud: shipgate is older than ${MIN_SHIPGATE_VERSION} — the HUD reads nothing and the publish gate is off.` })
      expect(warning?.props.color).toBe('warning')
      expect(await ui.find({ type: 'Text', text: /claude plugin update shipgate/ })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: /journalScript/ })).toBeDefined()
      expect((await ui.find({ type: 'Text', text: detail }))?.props.dimColor).toBe(true)
      expect(await ui.find({ key: 'tab-flow' })).toBeUndefined()
      await ui.unmount()
    })
  }

  test('a newer sidecar: one warning line above the pane of any view but Off; none at the known version', async ($, on) => {
    const text = '.claude/shipgate.json declares version 3; this HUD knows version 2 and reads only the keys it knows'
    expect(sidecarVersionText(3)).toBe(text)
    drawPane(on, bound(FLOW), { ...FRESH, sidecarVersion: 3 })
    const ui = await mountOwn($, PANE_DRAW)
    const warning = await ui.find({ type: 'Text', text })
    expect(warning?.props.color).toBe('warning')
    // above the timeline and the tabs, which still draw
    const order = (await ui.findAll({ type: 'Text', text: /^(\.claude\/shipgate\.json declares| IMP ● )/ })).map(t => t.text)
    expect(order).toEqual([text, ' IMP ● '])
    expect(await ui.find({ key: 'tab-flow' })).toBeDefined()
    await ui.unmount()
  })

  for (const view of [{ kind: 'Unbound', nearby: [] }, { kind: 'NoJournalScript' }, { kind: 'Outdated', sign: { kind: 'MissingTrace' } }, { kind: 'Failed', failure: { kind: 'Truncated' }, stale: null }] as const) {
    test(`a newer sidecar over ${view.kind}: the warning line, then the view's own pane`, async ($, on) => {
      drawPane(on, view, { ...FRESH, sidecarVersion: 3 })
      const ui = await mountOwn($, PANE_DRAW)
      expect(await ui.find({ type: 'Text', text: /^\.claude\/shipgate\.json declares version 3;/ })).toBeDefined()
      await ui.unmount()
    })
  }

  test('a newer sidecar over Off draws no warning; no newer sidecar draws none either', async ($, on) => {
    drawPane(on, { kind: 'Off' }, { ...FRESH, sidecarVersion: 3 })
    const ui = await mountOwn($, PANE_DRAW)
    expect(await ui.find({ type: 'Text', text: /declares version/ })).toBeUndefined()
    expect(await ui.find({ type: 'Text', text: 'No shipgate journal found in this project.' })).toBeDefined()
    await ui.unmount()
  })

  test('the known sidecar version: no warning over a bound view', async ($, on) => {
    drawPane(on, bound(FLOW), FRESH)
    const ui = await mountOwn($, PANE_DRAW)
    expect(await ui.find({ type: 'Text', text: /declares version/ })).toBeUndefined()
    await ui.unmount()
  })

  test('Failed with nothing shown before: the failure, no tabs', async ($, on) => {
    drawPane(on, { kind: 'Failed', failure: { kind: 'Exited', exitCode: 1, stderr: 'boom\n' }, stale: null }, FRESH)
    const ui = await mountOwn($, PANE_DRAW)
    expect((await ui.find({ type: 'Text', text: 'shipgate-hud: refresh failed — journal.py exited 1: boom' }))?.props.color).toBe('warning')
    expect(await ui.find({ key: 'tab-flow' })).toBeUndefined()
    await ui.unmount()
  })

  test('Failed over a stale position: the failure above it, the stale position noted and still drawn', async ($, on) => {
    drawPane(on, { kind: 'Failed', failure: { kind: 'Truncated' }, stale: FLOW }, FRESH)
    const ui = await mountOwn($, PANE_DRAW)
    expect((await ui.find({ type: 'Text', text: /^shipgate-hud: refresh failed — journal\.py printed more output than the HUD reads/ }))?.props.color).toBe('warning')
    expect(await ui.find({ type: 'Text', text: /last position read/ })).toBeDefined()
    expect(await ui.find({ type: 'Text', text: ' IMP ● ' })).toBeDefined()
    expect(await ui.find({ key: 'tab-flow' })).toBeDefined()
    await ui.unmount()
  })
})

describe('views: the tabs', () => {
  test('the default tab follows the phase', async () => {
    expect(DEFAULT_TAB.implement).toBe('plan')
    expect(DEFAULT_TAB.design).toBe('design')
    expect(DEFAULT_TAB.review).toBe('review')
    expect(DEFAULT_TAB.clarify).toBe('flow')
  })

  test('the tab row: each tab from TAB_VIEW, the active one inverted, the others and Refresh pressable', async ($, on) => {
    const pressed: string[] = []
    drawPane(on, bound(FLOW), { ...FRESH, tab: 'design' }, pressed)
    const ui = await mountOwn($, PANE_DRAW)
    expect((await ui.find({ type: 'Text', text: ' 3 Design ' }))?.props.inverse).toBe(true)
    expect(await ui.find({ key: 'tab-design' })).toBeUndefined()
    for (const tab of ['flow', 'plan', 'review'] as const) {
      expect((await ui.find({ key: `tab-${tab}` }))?.props.label).toBe(TAB_VIEW[tab].label)
    }
    await ui.press({ key: 'tab-flow' })
    await ui.press({ key: 'refresh' })
    expect(pressed).toEqual(['tab flow', 'refresh'])
    await ui.unmount()
  })

  test('Flow tab: the header, then the decisions newest first, a Veto only on the orchestrator\'s executive one', async ($, on) => {
    const pressed: string[] = []
    drawPane(on, bound(FLOW), { ...FRESH, tab: 'flow' }, pressed)
    const ui = await mountOwn($, PANE_DRAW)
    expect(await ui.find({ type: 'Text', text: `feature/golden-flow · v17 · implement since ${at('2026-10-01T11:53:00+00:00')}` })).toBeDefined()
    expect(await ui.find({ type: 'Text', text: '2 gate decisions, newest first · 1 open to veto' })).toBeDefined()
    const decisions = await ui.findAll({ type: 'Text', text: /^▎ / })
    expect(decisions.map(d => d.text)).toEqual(['▎ publish', '▎ clarify'])
    expect(decisions.map(d => d.props.color)).toEqual(['warning', 'claude'])
    expect((await ui.find({ type: 'Text', text: 'open the MR before the second review?' }))?.props.wrap).toBe('wrap')
    // seq 29: the orchestrator in executive mode; seq 42: the user's own decision
    expect((await ui.find({ key: 'veto-29' }))?.props.plain).toBeUndefined()
    expect(await ui.find({ key: 'veto-42' })).toBeUndefined()
    await ui.press({ key: 'veto-29' })
    expect(pressed).toEqual(['veto 29'])
    await ui.unmount()
  })

  test('Flow tab: an implied phase says so; a decision with no gate, question or answer draws what it has', async ($, on) => {
    const seq = must(eventSeq(5))
    const bare: Decision = { seq, gate: null, question: null, decision: null, raisedBy: 'orchestrator', mode: null, at: must(isoTime('2026-10-01T11:36:00+00:00')) }
    drawPane(on, bound({ ...NAMED, decisions: [bare] }), { ...FRESH, tab: 'flow' })
    const ui = await mountOwn($, PANE_DRAW)
    expect(await ui.find({ type: 'Text', text: /^feature\/golden-named · v3 · implement \(implied\) since \d\d:\d\d$/ })).toBeDefined()
    expect((await ui.find({ type: 'Text', text: '▎ ?' }))?.props.color).toBe('text')
    expect(await ui.find({ type: 'Text', text: `${at('2026-10-01T11:36:00+00:00')} · orchestrator` })).toBeDefined()
    expect(await ui.find({ type: 'Text', text: '  Q' })).toBeUndefined()
    expect(await ui.find({ key: 'veto-5' })).toBeUndefined()
    await ui.unmount()
  })

  test('Flow tab: no decision yet says so', async ($, on) => {
    drawPane(on, bound(STARTED), FRESH)
    const ui = await mountOwn($, PANE_DRAW)
    expect(await ui.find({ type: 'Text', text: 'No gate decisions recorded yet.' })).toBeDefined()
    await ui.unmount()
  })

  test('Plan tab: a stream with no worklog says so', async ($, on) => {
    drawPane(on, bound(DORMANT), { ...FRESH, tab: 'plan' })
    const ui = await mountOwn($, PANE_DRAW)
    expect(await ui.find({ type: 'Text', text: 'No worklog found for this stream.' })).toBeDefined()
    await ui.unmount()
  })

  test('Plan tab: the worklog it reads, and how the journal found it', async ($, on) => {
    drawPane(on, bound(NAMED), { ...FRESH, tab: 'plan' })
    const ui = await mountOwn($, PANE_DRAW)
    expect(await ui.find({ type: 'Text', text: 'docs/prd/golden-named.worklog.md · found by its name' })).toBeDefined()
    expect(await ui.find({ type: 'Text', text: '0/2 done · 2 unrecorded' })).toBeDefined()
    await ui.unmount()
  })

  // issue #4: a worklog that bolds the id (`- [x] **T002**: title`) still lists its task
  test('Plan tab: a task whose id the worklog bolds is listed, with its title', async ($, on) => {
    drawPane(on, bound(NAMED), { ...FRESH, tab: 'plan' })
    const ui = await mountOwn($, PANE_DRAW)
    expect(await ui.find({ type: 'Text', text: '◐ T002' })).toBeDefined()
    expect(await ui.find({ type: 'Text', text: 'a bold id' })).toBeDefined()
    expect(await ui.find({ type: 'Text', text: 'No Build Plan found in the worklog.' })).toBeUndefined()
    await ui.unmount()
  })

  test('Plan tab: a Build Plan that lists no task', async ($, on) => {
    const plan = FLOW.plan === null ? null : { ...FLOW.plan, tasks: [] }
    drawPane(on, bound({ ...FLOW, plan }), { ...FRESH, tab: 'plan' })
    const ui = await mountOwn($, PANE_DRAW)
    expect(await ui.find({ type: 'Text', text: 'No Build Plan found in the worklog.' })).toBeDefined()
    await ui.unmount()
  })

  test('Design tab: the ADRs with their status, then the Design sections, the first open, the others pressable', async ($, on) => {
    const pressed: string[] = []
    drawPane(on, bound(FLOW), { ...FRESH, tab: 'design' }, pressed)
    const ui = await mountOwn($, PANE_DRAW, 'desktop')
    // the flow stream names two ADRs; the fixture text gives both one title
    expect((await ui.findAll({ type: 'Text', text: /^◆ 0007\. Example decision · accepted$/ })).length).toBe(2)
    expect(await ui.find({ type: 'Text', text: /accepted/ })).toBeDefined()
    expect((await ui.find({ key: 'design-md-approach' }))?.text).toContain('Minimal change')
    expect(await ui.find({ key: 'design-md-architecture' })).toBeUndefined()
    await ui.press({ key: 'design-architecture' })
    expect(pressed).toEqual(['design architecture'])
    await ui.unmount()
  })

  test('Design tab: the section the state names is open', async ($, on) => {
    drawPane(on, bound(FLOW), { ...FRESH, tab: 'design', designOpen: 'architecture' })
    const ui = await mountOwn($, PANE_DRAW, 'desktop')
    expect((await ui.find({ key: 'design-md-architecture' }))?.text).toContain('- parser')
    expect(await ui.find({ key: 'design-md-approach' })).toBeUndefined()
    await ui.unmount()
  })

  test('Design tab: no ADR, no worklog', async ($, on) => {
    drawPane(on, bound(STARTED), { ...FRESH, tab: 'design' })
    const ui = await mountOwn($, PANE_DRAW)
    expect(await ui.find({ type: 'Text', text: 'No ADR committed.' })).toBeDefined()
    expect(await ui.find({ type: 'Text', text: 'No worklog committed yet.' })).toBeDefined()
    await ui.unmount()
  })
})

const SVG_SOURCE = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><rect width="10" height="10"/></svg>'

/** The flow stream with `worklog` as its worklog's text, drawn on the Design tab with `open` open. */
const drawDesign = (on: On, worklog: string, open: string | null = null): void =>
  drawPane(on, bound(positionOf(POSITION_GOLDEN.flow, worklog)), { ...FRESH, tab: 'design', designOpen: open })

describe('design diagrams', () => {
  test('terminal: a flowchart is a box-drawing picture, an svg block is xml Code, no Svg', async ($, on) => {
    drawDesign(on, WORKLOG_WITH_DIAGRAMS)
    const ui = await mountOwn($, PANE_DRAW)
    // the prose around the blocks stays Markdown
    expect((await ui.find({ key: 'design-md-data-flow' }))?.text).toContain('through a queue')
    expect(await ui.find({ type: 'Markdown', text: /only writer of record/ })).toBeDefined()
    // every label inside a box, every edge a line with a head, all on one row of a picture
    const middle = await ui.find({ type: 'Text', text: /│ api │/ })
    expect(middle?.text).toMatch(/^│ api │───enqueue──►│ queue │───drain──►│ worker │───write──►│ store │\s*$/)
    expect(await ui.find({ type: 'Text', text: /^┌─────┐ / })).toBeDefined()
    expect(await ui.find({ type: 'Text', text: /\[api\] ──enqueue──► \[queue\]/ })).toBeUndefined()
    expect(await ui.find({ type: 'Text', text: /^diagram / })).toBeUndefined()
    expect(await ui.find({ type: 'Svg' })).toBeUndefined()
    const code = await ui.find({ type: 'Code' })
    expect(code?.props.language).toBe('xml')
    expect(code?.props.source).toBe(SVG_SOURCE)
    await ui.unmount()
  })

  test('terminal: an LR picture wider than the pane is drawn top to bottom', async ($, on) => {
    drawDesign(on, WORKLOG_WITH_DIAGRAMS)
    const ui = await mountOwn($, PANE_DRAW, 'terminal', 40)
    expect(await ui.find({ type: 'Text', text: /^ │ api │/ })).toBeDefined()
    expect((await ui.findAll({ type: 'Text', text: /^\s*▼\s*$/ })).length).toBe(3)
    expect(await ui.find({ type: 'Text', text: /enqueue/ })).toBeDefined()
    expect(await ui.find({ type: 'Text', text: /►/ })).toBeUndefined()
    expect(await ui.find({ type: 'Text', text: /^diagram / })).toBeUndefined()
    await ui.unmount()
  })

  test('terminal: a chart too wide either way is the text form under a note', async ($, on) => {
    // a chain is wide left to right; a fan of eight is wide top to bottom
    const chain = Array.from({ length: 6 }, (_, i) => `  n${i} --> n${i + 1}`).join('\n')
    const fan = '  n0 --> m1 & m2 & m3 & m4 & m5 & m6 & m7 & m8'
    drawDesign(on, WORKLOG_WITH_DIAGRAMS.replace(/flowchart LR\n[^`]*/, `flowchart LR\n${chain}\n${fan}\n`))
    const ui = await mountOwn($, PANE_DRAW, 'terminal', 40)
    const note = await ui.find({ type: 'Text', text: /^diagram is \d+ columns wide; the pane has 40$/ })
    expect(note?.props.dimColor).toBe(true)
    expect(await ui.find({ type: 'Text', text: /^\[n0\] ──► \[n1\]/ })).toBeDefined()
    expect(await ui.find({ type: 'Text', text: /│ n0 │/ })).toBeUndefined()
    await ui.unmount()
  })

  test('terminal: a chart over 60 nodes is the text form under a note', async ($, on) => {
    const chain = Array.from({ length: 60 }, (_, i) => `  n${i} --> n${i + 1}`).join('\n')
    drawDesign(on, WORKLOG_WITH_DIAGRAMS.replace(/flowchart LR\n[^`]*/, `flowchart LR\n${chain}\n`))
    const ui = await mountOwn($, PANE_DRAW)
    expect(await ui.find({ type: 'Text', text: 'diagram has 61 nodes; the pane draws up to 60' })).toBeDefined()
    expect(await ui.find({ type: 'Text', text: /^\[n0\] ──► \[n1\]/ })).toBeDefined()
    await ui.unmount()
  })

  test('terminal: an LR chart whose TD retry is over 200 rows is the text form under a rows note', async ($, on) => {
    // 46 boxes in a row: 447 columns left to right, 274 rows top to bottom
    const chain = Array.from({ length: 45 }, (_, i) => `  n${i} --> n${i + 1}`).join('\n')
    drawDesign(on, WORKLOG_WITH_DIAGRAMS.replace(/flowchart LR\n[^`]*/, `flowchart LR\n${chain}\n`))
    const ui = await mountOwn($, PANE_DRAW)
    const note = await ui.find({ type: 'Text', text: 'diagram is 274 rows tall; the pane draws up to 200' })
    expect(note?.props.dimColor).toBe(true)
    expect(await ui.find({ type: 'Text', text: /^\[n0\] ──► \[n1\]/ })).toBeDefined()
    expect(await ui.find({ type: 'Text', text: /│ n0 │/ })).toBeUndefined()
    await ui.unmount()
  })

  test('terminal: the grid fits the room under the indent, not the 40-column floor', async ($, on) => {
    // 39 columns left to right, 55 top to bottom; the section is indented by 2
    const chart = '  n0 --> m1 & m2 & m3 & m4 & m5 & m6 & m7 & m8\n  m1 --> z[zzzzzzzzzzzzzzz]'
    drawDesign(on, WORKLOG_WITH_DIAGRAMS.replace(/flowchart LR\n[^`]*/, `flowchart LR\n${chart}\n`))
    // 40 columns leave a room of 38: the 39-column picture does not fit
    const ui = await mountOwn($, PANE_DRAW, 'terminal', 40)
    expect(await ui.find({ type: 'Text', text: 'diagram is 39 columns wide; the pane has 40' })).toBeDefined()
    expect(await ui.find({ type: 'Text', text: /^\[n0\] ──► \[m1\]/ })).toBeDefined()
    expect(await ui.find({ type: 'Text', text: /│ n0 │/ })).toBeUndefined()
    await ui.unmount()
    // 41 columns leave a room of 39: the picture is drawn
    const ui2 = await mountOwn($, PANE_DRAW, 'terminal', 41)
    expect(await ui2.find({ type: 'Text', text: /│ n0 │/ })).toBeDefined()
    expect(await ui2.find({ type: 'Text', text: /^diagram / })).toBeUndefined()
    await ui2.unmount()
  })

  test('terminal: a back edge is listed under the picture in the one-line form', async ($, on) => {
    drawDesign(on, WORKLOG_WITH_DIAGRAMS.replace(/flowchart LR\n[^`]*/, 'flowchart LR\n  a --> b --> a\n'))
    const ui = await mountOwn($, PANE_DRAW)
    expect(await ui.find({ type: 'Text', text: /^│ a │──►│ b │/ })).toBeDefined()
    expect(await ui.find({ type: 'Text', text: '[b] ──► [a]' })).toBeDefined()
    expect(await ui.find({ type: 'Text', text: '[a] ──► [b]' })).toBeUndefined()
    await ui.unmount()
  })

  test('desktop: a flowchart and an svg block are Svg with the section title as alt', async ($, on) => {
    drawDesign(on, WORKLOG_WITH_DIAGRAMS)
    const ui = await mountOwn($, PANE_DRAW, 'desktop')
    const drawings = await ui.findAll({ type: 'Svg' })
    expect(drawings.length).toBe(2)
    const [chart, block] = drawings
    expect(String(chart?.props.source).startsWith('<svg')).toBe(true)
    expect(chart?.props.source).toContain('queue')
    expect(chart?.props.alt).toBe('Data flow')
    expect(block?.props.source).toBe(SVG_SOURCE)
    expect(block?.props.alt).toBe('Data flow')
    expect(await ui.find({ type: 'Code' })).toBeUndefined()
    expect(await ui.find({ type: 'Text', text: /──►/ })).toBeUndefined()
    await ui.unmount()
  })

  for (const surface of ['terminal', 'desktop'] as const) {
    test(`${surface}: a sequenceDiagram is mermaid Code`, async ($, on) => {
      drawDesign(on, WORKLOG_WITH_DIAGRAMS, 'sequence')
      const ui = await mountOwn($, PANE_DRAW, surface)
      const code = await ui.find({ type: 'Code' })
      expect(code?.props.language).toBe('mermaid')
      expect(code?.props.source).toContain('sequenceDiagram')
      expect(await ui.find({ type: 'Svg' })).toBeUndefined()
      await ui.unmount()
    })
  }

  test('desktop: a drawing over the Svg limit is the text form or xml Code with a note; Code is passed whole, the engine cuts Code at 100000', async ($, on) => {
    // a 450-node chain lays out far past 131072 characters of SVG; the svg block is padded past it
    const chain = Array.from({ length: 450 }, (_, i) => `  n${i}[node ${i}] --> n${i + 1}`).join('\n')
    const bigSvg = SVG_SOURCE.replace('<rect width="10" height="10"/>', '<rect width="10" height="10"/>'.repeat(5000))
    drawDesign(on, WORKLOG_WITH_DIAGRAMS.replace(/flowchart LR\n[^`]*/, `flowchart LR\n${chain}\n`).replace(SVG_SOURCE, bigSvg))
    const ui = await mountOwn($, PANE_DRAW, 'desktop')
    expect(await ui.find({ type: 'Svg' })).toBeUndefined()
    const notes = await ui.findAll({ type: 'Text', text: /^diagram too large to draw as a picture \(\d+ characters\)$/ })
    expect(notes.length).toBe(2)
    expect(notes[1]?.text).toBe(`diagram too large to draw as a picture (${bigSvg.length} characters)`)
    expect(await ui.find({ type: 'Text', text: /\[node 0\] ──► \[node 1\]/ })).toBeDefined()
    const code = await ui.find({ type: 'Code' })
    expect(code?.props.language).toBe('xml')
    const drawn = String(code?.props.source)
    const tail = /\n… (\d+) more characters, not drawn$/.exec(drawn)
    const kept = drawn.slice(0, tail?.index ?? drawn.length)
    // the engine cuts what one drawing shows at 100000 characters and reports the rest it got
    expect(tail).not.toBeNull()
    expect(bigSvg.startsWith(kept)).toBe(true)
    expect(kept.length + Number(tail?.[1])).toBe(bigSvg.length)
    await ui.unmount()
  })
})

// The review tab (T026): TAB_VIEW.review drawn by a Pane hook of the test's own (the plugin under
// test answers only its own Pane id), from a position and a review state the test builds, with
// actions that record each press. The test kit names the test's own hooks' elements `test`.

/** Whose elements the test's own hooks draw, and the Pane instance the review hook answers. */
const TEST_HOOKS = 'test'
const REVIEW_TAB_ID = 'review-tab'

/** The capture time of the fixture boards, and a verdict an hour before and an hour after it. */
const CAPTURED_AT = must(isoTime('2026-10-01T11:00:00+00:00'))
const VERDICT_BEFORE = '2026-10-01T10:00:00+00:00'
const VERDICT_AFTER = '2026-10-01T12:00:00+00:00'

const SC1 = must(criterionId('SC-001'))
const SC2 = must(criterionId('SC-002'))
const OTHER_STREAM = must(streamName('feat/other-stream'))

/** The fixture return captured under `stream` as round `round`, unmarked. */
const boardOf = (round = 1, stream: StreamName | null = REVIEW_STREAM, ret: unknown = REVIEW_RETURN, at: IsoTime = CAPTURED_AT): ReviewBoard => {
  const decoded = decodeReviewReturn(ret)
  if (!decoded.ok) throw new Error(`fixture: ${decoded.error.path}`)
  return { ...toReviewBoard(decoded.value, null, stream, at), round }
}

const stateOf = (boards: readonly ReviewBoard[], open: OpenRound = { kind: 'newest' }): ReviewState => ({ ...EMPTY_REVIEW, boards, open })

/** Draws the Review tab for `position` and `review` beneath the plugin; `pressed` records every action, in order. */
const drawReviewTab = (on: On, position: Position, review: ReviewState, pressed: string[]): void => {
  const actions: Actions = {
    setTab: tab => pressed.push(`tab ${tab}`),
    openDesign: slug => pressed.push(`design ${slug}`),
    veto: decision => pressed.push(`veto ${decision.seq}`),
    refresh: () => pressed.push('refresh'),
    openPane: () => pressed.push('pane'),
    accept: (id, index) => pressed.push(`accept ${id} ${index}`),
    kill: (id, index) => pressed.push(`kill ${id} ${index}`),
    tick: id => pressed.push(`tick ${id}`),
    openRound: open => pressed.push(`open ${open.kind === 'round' ? open.id : open.kind}`),
  }
  on('ui.render', { component: 'Pane', requestId: REVIEW_TAB_ID }, async ($, e) => {
    // cast: the test kit's element table for the surface, as uiOf (register.tsx) narrows it
    const ui = $.ui.resolve(e) as unknown as Ui
    return TAB_VIEW.review.body(ui, position, { tab: 'review', designOpen: null, columns: e.props.bodyColumns, review, sidecarVersion: null, header: null }, actions)
  })
}

/** A test of the Review tab drawn for `position` and `review`; the body gets `$` and the presses recorded so far. */
const reviewTest = (name: string, position: Position, review: ReviewState, body: ($: Engine, pressed: readonly string[]) => Promise<void>): void => {
  test(name, async ($, on) => {
    const pressed: string[] = []
    drawReviewTab(on, position, review, pressed)
    await body($, pressed)
  })
}

const mountReview = ($: Engine, surface: 'terminal' | 'desktop' = 'terminal', columns = 100) =>
  $.ui.mount({ plugin: TEST_HOOKS, surface, component: 'Pane', requestId: REVIEW_TAB_ID, props: { ...PANE.props, bodyColumns: columns } })

/** The counts' first line at 100 columns; `unverified 1 · open N` packs onto the next. */
const COUNTS = 'found 9 · deduped 7 · candidates 5 · survivors 4 · killed 1 · below floor 2 · refuters 6/5'

/** A return whose one survivor has a label outside the four and a confidence that is no number. */
const ODD_RETURN = { ...REVIEW_RETURN, survivors: [{ ...REVIEW_RETURN.survivors[0], severity: 'nit', confidence: 'high' }] }

/** The fixture return with the LOW finding's file reported absolute, as a workflow may. */
const ABSOLUTE_RETURN = {
  ...REVIEW_RETURN,
  survivors: REVIEW_RETURN.survivors.map(survivor => (survivor.file === 'src/util/format.ts' ? { ...survivor, file: '/abs/pkg/src/util/format.ts' } : survivor)),
}

describe('review tab', () => {
  test('the Review tab is labelled Review on hotkey 4', async () => {
    expect([TAB_VIEW.review.label, TAB_VIEW.review.hotkey]).toEqual(['Review', '4'])
  })

  for (const surface of ['terminal', 'desktop'] as const) {
    reviewTest(`${surface}: the board's survivors grouped by severity, then killed and below floor, then the criteria`, REVIEW_POSITION, stateOf([boardOf()]), async $ => {
      const ui = await mountReview($, surface)
      expect(await ui.find({ type: 'Text', text: COUNTS })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: 'unverified 1 · open 4' })).toBeDefined()
      const headers = await ui.findAll({ type: 'Text', text: /^ {2}(BLOCKER|HIGH|MEDIUM|LOW) \(\d+\)$/ })
      expect(headers.map(h => h.text)).toEqual(['  BLOCKER (1)', '  HIGH (2)', '  LOW (1)'])
      const cards = await ui.findAll({ type: 'Text', text: /^▎ / })
      expect(cards.map(c => c.text)).toEqual(['▎ BLOCKER', '▎ HIGH', '▎ HIGH', '▎ LOW'])
      expect(cards.map(c => c.props.color)).toEqual(['error', 'error', 'error', 'text'])
      expect(await ui.find({ type: 'Text', text: '95% · held 0/2 · correctness' })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: '90% · refuters-died 1/2 · correctness+conventions+design' })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: '85% · unverified-cap 0/0 · correctness' })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: '70% · not-targeted 0/0 · simplicity+security+conventions+design' })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: 'src/util/format.ts:?' })).toBeDefined()
      for (const index of [0, 1, 2, 3]) {
        expect(await ui.find({ key: `accept-${index}` })).toBeDefined()
        expect(await ui.find({ key: `kill-${index}` })).toBeDefined()
      }
      // killed and below-floor entries: a dim head, then the location and the summary as on a card
      expect(await ui.find({ type: 'Text', text: 'KILLED (1)' })).toBeDefined()
      expect((await ui.find({ type: 'Text', text: 'HIGH · q=2/2' }))?.props.dimColor).toBe(true)
      expect(await ui.find({ type: 'Text', text: 'src/parse.ts:10' })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: 'BELOW FLOOR (2)' })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: 'HIGH · 40%' })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: 'src/cache/store.ts:77' })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: 'The cache key ignores the locale.' })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: 'SUCCESS CRITERIA' })).toBeDefined()
      expect(await ui.find({ key: 'sc-SC-002' })).toBeDefined()
      await ui.unmount()
    })
  }

  reviewTest('a label outside the four is drawn as given in the text colour; a confidence the return lacked is ?%', REVIEW_POSITION, stateOf([boardOf(1, REVIEW_STREAM, ODD_RETURN)]), async $ => {
    const ui = await mountReview($)
    expect(await ui.find({ type: 'Text', text: '  nit (1)' })).toBeDefined()
    expect((await ui.find({ type: 'Text', text: '▎ nit' }))?.props.color).toBe('text')
    expect(await ui.find({ type: 'Text', text: /^\?% · held 0\/2/ })).toBeDefined()
    await ui.unmount()
  })

  reviewTest('no board yet: the tab names the stream and the phase, then the criteria', REVIEW_POSITION, EMPTY_REVIEW, async $ => {
    const ui = await mountReview($)
    expect(await ui.find({ type: 'Text', text: 'No review captured for feat/example-stream yet (phase review).' })).toBeDefined()
    expect((await ui.find({ key: 'sc-SC-001' }))?.props.label).toBe('☐')
    await ui.unmount()
  })

  reviewTest('no board and no phase yet: the tab says the stream has entered none', { ...REVIEW_POSITION, current: null }, EMPTY_REVIEW, async $ => {
    const ui = await mountReview($)
    expect(await ui.find({ type: 'Text', text: 'No review captured for feat/example-stream yet (no phase entered).' })).toBeDefined()
    await ui.unmount()
  })

  /** The golden dispositions stream (a verdict, no board, three folded keys) with the review position's two PRD criteria. */
  const VERDICT_ONLY: Position = { ...positionOf(POSITION_GOLDEN.dispositions), criteria: REVIEW_POSITION.criteria }

  reviewTest('#5: no board, a verdict: the round the verdict gives, its note, each folded key with its state, then the criteria', VERDICT_ONLY, EMPTY_REVIEW, async $ => {
    const ui = await mountReview($)
    // the golden verdict recorded no round of its own (review_round null): no round number (#129)
    const header = `verdict ready · ${at('2026-10-01T11:20:00+00:00')}`
    expect((await ui.find({ type: 'Text', text: header }))?.props.bold).toBe(true)
    expect(await ui.find({ type: 'Text', text: 'the round closes' })).toBeDefined()
    expect(await ui.find({ type: 'Text', text: /^No review captured/ })).toBeUndefined()
    // one line per folded key, in key order, each state in its colour
    const keys = await ui.findAll({ type: 'Text', text: /^src\/(golden|other)\.py:/ })
    expect(keys.map(key => key.text)).toEqual(['src/golden.py:12', 'src/golden.py:30', 'src/other.py:?'])
    // each label journal.py printed sits dim beside its key (shipgate 0.22.0; a 0.21.0 journal.py prints none)
    const labels = Object.values(POSITION_GOLDEN.dispositions.dispositions).flatMap(entry => ('label' in entry && typeof entry.label === 'string' ? [entry.label] : []))
    for (const label of labels) expect((await ui.find({ type: 'Text', text: ` · ${label}` }))?.props.dimColor).toBe(true)
    expect((await ui.findAll({ type: 'Text', text: /^ · / })).length).toBe(labels.length)
    expect((await ui.find({ type: 'Text', text: /^fixed$/ }))?.props.color).toBe('success')
    expect((await ui.find({ type: 'Text', text: /^deferred$/ }))?.props.dimColor).toBe(true)
    // a golden fixing draws as its staleness says (HUD ADR 0008, amended): live in the warning colour, stale as a dim `fixing?`
    for (const entry of Object.values(VERDICT_ONLY.dispositions).filter(folded => folded.state === 'fixing')) {
      const drawn = await ui.find({ type: 'Text', text: new RegExp(`^${drawnStateOf(entry, VERDICT_ONLY.lastVerdict).replace('?', '\\?')}$`) })
      if (isStaleFixing(entry, VERDICT_ONLY.lastVerdict)) expect(drawn?.props.dimColor).toBe(true)
      else expect(drawn?.props.color).toBe('warning')
    }
    // no card, so no buttons; then the SC checklist
    expect(await ui.find({ key: 'accept-0' })).toBeUndefined()
    expect(await ui.find({ type: 'Text', text: 'SUCCESS CRITERIA' })).toBeDefined()
    expect(await ui.find({ key: 'sc-SC-001' })).toBeDefined()
    const order = (await ui.findAll({ type: 'Text', text: /^(verdict ready ·|the round closes|src\/other\.py:\?|SUCCESS CRITERIA)/ })).map(t => t.text)
    expect(order).toEqual([header, 'the round closes', 'src/other.py:?', 'SUCCESS CRITERIA'])
    await ui.unmount()
  })

  reviewTest(
    '#5: no board and no verdict yet, but a folded disposition: round 1 in progress, no note',
    withDispositions(REVIEW_POSITION, { 'src/a.ts:3': { state: 'fixing', seq: 4, at: VERDICT_BEFORE } }),
    EMPTY_REVIEW,
    async $ => {
      const ui = await mountReview($)
      expect(await ui.find({ type: 'Text', text: 'round 1 · in progress' })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: 'src/a.ts:3' })).toBeDefined()
      expect((await ui.find({ type: 'Text', text: /^fixing$/ }))?.props.color).toBe('warning')
      expect(await ui.find({ type: 'Text', text: /^No review captured/ })).toBeUndefined()
      await ui.unmount()
    },
  )

  reviewTest(
    '#5: a verdict with a later round number and no note: its round, no note line',
    withVerdict(REVIEW_POSITION, { seq: 60, at: VERDICT_AFTER, verdict: 'not-ready', verdictCount: 3 }),
    EMPTY_REVIEW,
    async $ => {
      const ui = await mountReview($)
      expect(await ui.find({ type: 'Text', text: `round 3 · verdict not-ready · ${at(VERDICT_AFTER)}` })).toBeDefined()
      await ui.unmount()
    },
  )

  reviewTest(
    '#129: a verdict with its own round prints that round, not the count of verdicts',
    withVerdict(REVIEW_POSITION, { seq: 60, at: VERDICT_AFTER, verdict: 'not-ready', verdictCount: 3, reviewRound: { kind: 'Own', round: 1 } }),
    EMPTY_REVIEW,
    async $ => {
      const ui = await mountReview($)
      expect((await ui.find({ type: 'Text', text: `round 1 · verdict not-ready · ${at(VERDICT_AFTER)}` }))?.props.bold).toBe(true)
      expect(await ui.find({ type: 'Text', text: /^round 3 ·/ })).toBeUndefined()
      await ui.unmount()
    },
  )

  test('#129: the round header prints the own round, no round for a verdict that recorded none, the count for an older shipgate', () => {
    const titleOf = (reviewRound: ReviewRound): string =>
      verdictRoundTitle(withVerdict(REVIEW_POSITION, { seq: 60, at: VERDICT_AFTER, verdict: 'ready', verdictCount: 3, reviewRound }))
    expect(titleOf({ kind: 'Own', round: 1 })).toBe(`round 1 · verdict ready · ${at(VERDICT_AFTER)}`)
    expect(titleOf({ kind: 'Own', round: 0 })).toBe(`round 0 · verdict ready · ${at(VERDICT_AFTER)}`)
    expect(titleOf({ kind: 'None' })).toBe(`verdict ready · ${at(VERDICT_AFTER)}`)
    expect(titleOf({ kind: 'Unprinted' })).toBe(`round 3 · verdict ready · ${at(VERDICT_AFTER)}`)
    // before the first verdict the header is unchanged
    expect(verdictRoundTitle(REVIEW_POSITION)).toBe('round 1 · in progress')
  })

  /**
   * SC-001 (HUD ADR 0009): a verdict, folded keys and the worklog's review notes. One key is
   * exact, one is a path tail in another case, one is a free label, one carries a label that
   * names a note, one matches nothing.
   */
  const WITH_NOTES: Position = {
    ...withDispositions(withVerdict(REVIEW_POSITION, { seq: 60, at: VERDICT_AFTER, verdict: 'not-ready', verdictCount: 2 }), {
      'src/api/handler.ts:42': { state: 'fixed', seq: 55, at: VERDICT_BEFORE },
      'widget/Widget.test.ts:?': { state: 'deferred', seq: 56, at: VERDICT_BEFORE },
      'flush-older-sync': { state: 'fixing', seq: 57, at: VERDICT_BEFORE },
      'lib/report/build.ts:5': { state: 'rejected', seq: 58, at: VERDICT_BEFORE, label: 'stale-report' },
      'src/none.ts:1': { state: 'deferred', seq: 59, at: VERDICT_BEFORE },
    }),
    reviewNotes: parseReviewNotes(REVIEW_WORKLOG),
  }
  const HANDLER = 'the handler writes before the check.'
  const WIDGET = 'the widget test misses the empty case.'
  const FLUSH = 'The sync flush drops older rows when flush-older-sync runs twice.'
  const REPORT = 'stale-report: the report reads an old snapshot.'

  reviewTest('SC-001: each key that matches a worklog note shows its first sentence under it, dim; the unmatched key stays bare; a label sits beside its key', WITH_NOTES, EMPTY_REVIEW, async $ => {
    const ui = await mountReview($)
    const lines = await ui.findAll({ type: 'Text', text: /^(flush-older-sync|lib\/report|src\/api|src\/none|widget\/|the handler|the widget|The sync| · |stale-report:)/ })
    expect(lines.map(line => line.text)).toEqual([
      'flush-older-sync',
      FLUSH,
      'lib/report/build.ts:5',
      ' · stale-report',
      REPORT,
      'src/api/handler.ts:42',
      HANDLER,
      'src/none.ts:1',
      'widget/Widget.test.ts:?',
      WIDGET,
    ])
    for (const sentence of [FLUSH, REPORT, HANDLER, WIDGET]) expect((await ui.find({ type: 'Text', text: sentence }))?.props.dimColor).toBe(true)
    expect((await ui.find({ type: 'Text', text: ' · stale-report' }))?.props.dimColor).toBe(true)
    // the key's own text stays plain; the state is still drawn
    expect((await ui.find({ type: 'Text', text: 'lib/report/build.ts:5' }))?.props.dimColor).toBeFalsy()
    expect((await ui.find({ type: 'Text', text: /^rejected$/ }))?.props.color).toBe('error')
    await ui.unmount()
  })

  reviewTest('SC-001 at 40 columns: the sentence is cut to the width less its indent; the label gets the room the key leaves', WITH_NOTES, EMPTY_REVIEW, async $ => {
    const ui = await mountReview($, 'terminal', 40)
    const flush = await ui.find({ type: 'Text', text: /^The sync flush/ })
    expect(flush?.text).toBe(`${[...FLUSH].slice(0, 37).join('')}…`)
    // 40 - `rejected` - the gap leaves 30 cells; the key takes 21, ` · ` 3, the label the 6 left
    expect(await ui.find({ type: 'Text', text: ' · stale…' })).toBeDefined()
    expect(await ui.find({ type: 'Text', text: /^rejected$/ })).toBeDefined()
    await ui.unmount()
  })

  reviewTest(
    'a key that leaves fewer than 4 cells drops its label; the key keeps its room and the state is never cut',
    withDispositions(REVIEW_POSITION, { [`${'deep/'.repeat(30)}file.ts:7`]: { state: 'deferred', seq: 4, at: VERDICT_BEFORE, label: 'a-label' } }),
    EMPTY_REVIEW,
    async $ => {
      const ui = await mountReview($, 'terminal', 40)
      expect(await ui.find({ type: 'Text', text: /a-label/ })).toBeUndefined()
      expect((await ui.find({ type: 'Text', text: /^….*file\.ts:7$/ }))?.text).toBe('…/deep/deep/deep/file.ts:7')
      expect(await ui.find({ type: 'Text', text: /^deferred$/ })).toBeDefined()
      await ui.unmount()
    },
  )

  reviewTest(
    'F17: a key with control characters is drawn without them; the raw key still finds its note',
    {
      ...withDispositions(REVIEW_POSITION, { 'src/a\u001b[2Jb.ts:4': { state: 'fixed', seq: 4, at: VERDICT_BEFORE } }),
      reviewNotes: parseReviewNotes('# Review round 1\n- `src/a\u001b[2Jb.ts:4` — the key matched raw.\n'),
    },
    EMPTY_REVIEW,
    async $ => {
      const ui = await mountReview($)
      expect(await ui.find({ type: 'Text', text: 'src/a[2Jb.ts:4' })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: /\u001b/ })).toBeUndefined()
      expect(await ui.find({ type: 'Text', text: 'the key matched raw.' })).toBeDefined()
      await ui.unmount()
    },
  )

  reviewTest(
    'a note with an empty sentence draws no line under its key',
    { ...withDispositions(REVIEW_POSITION, { 'src/c.ts:3': { state: 'fixed', seq: 4, at: VERDICT_BEFORE } }), reviewNotes: parseReviewNotes('# Review round 1\n- `src/c.ts:3`\n') },
    EMPTY_REVIEW,
    async $ => {
      const ui = await mountReview($)
      expect(await ui.find({ type: 'Text', text: 'src/c.ts:3' })).toBeDefined()
      expect((await ui.findAll({ type: 'Text' })).filter(t => t.props.dimColor === true && t.text.trim() === '')).toEqual([])
      await ui.unmount()
    },
  )

  /** A position with long folded keys, each in a state whose word is long. */
  const LONG_KEYS = withDispositions(REVIEW_POSITION, {
    [`${'deep/'.repeat(30)}file.ts:7`]: { state: 'deferred', seq: 4, at: VERDICT_BEFORE },
    'shipgate-hud/hooks/register.tsx:1406': { state: 'fixing', seq: 5, at: VERDICT_BEFORE },
  })

  reviewTest('#5 at 40 columns: a long key\'s head is cut, its line and file kept; the state is never cut', LONG_KEYS, EMPTY_REVIEW, async $ => {
    const ui = await mountReview($, 'terminal', 40)
    const deep = await ui.find({ type: 'Text', text: /^….*file\.ts:7$/ })
    expect(deep?.text).toBe('…/deep/deep/deep/file.ts:7')
    expect([...(deep?.text ?? '')].length).toBeLessThanOrEqual(40 - 'deferred'.length - 2)
    expect(await ui.find({ type: 'Text', text: '…/hooks/register.tsx:1406' })).toBeDefined()
    expect(await ui.find({ type: 'Text', text: /^deferred$/ })).toBeDefined()
    expect(await ui.find({ type: 'Text', text: /^fixing$/ })).toBeDefined()
    await ui.unmount()
  })

  reviewTest('#5 at 120 columns: a key that fits is drawn whole beside its state', LONG_KEYS, EMPTY_REVIEW, async $ => {
    const ui = await mountReview($, 'terminal', 120)
    expect(await ui.find({ type: 'Text', text: 'shipgate-hud/hooks/register.tsx:1406' })).toBeDefined()
    expect(await ui.find({ type: 'Text', text: /^fixing$/ })).toBeDefined()
    await ui.unmount()
  })

  for (const columns of [40, 120]) {
    reviewTest(
      `a card's state at ${columns} columns is drawn whole in a cell that does not shrink; the meta gives way`,
      withDispositions(REVIEW_POSITION, {
        'src/orders/cancel.ts:4': { state: 'deferred', seq: 52, at: VERDICT_AFTER },
        'src/orders/cancel.ts:8': { state: 'fixing', seq: 52, at: VERDICT_AFTER },
      }),
      stateOf([boardOf(1, REVIEW_STREAM, REVIEW_RETURN_CANON)]),
      async $ => {
        const ui = await mountReview($, 'terminal', columns)
        for (const state of [/^deferred$/, /^fixing$/]) {
          const text = await ui.find({ type: 'Text', text: state })
          expect(text).toBeDefined()
        }
        // every state cell holds its whole word and never shrinks
        const cellsOfState = (await ui.findAll({ type: 'Box', text: /^(deferred|fixing)$/ })).filter(box => box.props.flexShrink === 0)
        expect(cellsOfState.length).toBeGreaterThanOrEqual(2)
        // the meta is cut to the room the severity, the canon tag and the state leave
        const metas = await ui.findAll({ type: 'Text', text: /^\d+% · / })
        expect(metas.length).toBe(2)
        expect(metas.every(meta => [...meta.text].length <= columns - 10 - 'fixing'.length - 2)).toBe(true)
        if (columns === 40) expect(metas.some(meta => meta.text.endsWith('…'))).toBe(true)
        await ui.unmount()
      },
    )
  }

  reviewTest('#5: a board, when held, wins over the round the verdict gives', { ...VERDICT_ONLY, stream: REVIEW_STREAM }, stateOf([boardOf()]), async $ => {
    const ui = await mountReview($)
    expect(await ui.find({ type: 'Text', text: COUNTS })).toBeDefined()
    expect(await ui.find({ type: 'Text', text: /^(round \d+ · )?verdict ready ·/ })).toBeUndefined()
    expect(await ui.find({ type: 'Text', text: 'the round closes' })).toBeUndefined()
    await ui.unmount()
  })

  reviewTest('a board held for another stream is not drawn; the criteria still list', REVIEW_POSITION, stateOf([boardOf(1, OTHER_STREAM)]), async $ => {
    const ui = await mountReview($)
    expect(await ui.find({ type: 'Text', text: COUNTS })).toBeUndefined()
    expect(await ui.find({ type: 'Text', text: /^No review captured for feat\/example-stream/ })).toBeDefined()
    expect(await ui.find({ key: 'sc-SC-001' })).toBeDefined()
    await ui.unmount()
  })

  reviewTest('a board captured with no stream is drawn for the stream shown', REVIEW_POSITION, stateOf([boardOf(1, null)]), async $ => {
    const ui = await mountReview($)
    expect(await ui.find({ type: 'Text', text: COUNTS })).toBeDefined()
    expect(await ui.find({ key: 'round-?:1' })).toBeDefined()
    await ui.unmount()
  })

  reviewTest(
    'criteria pre-ticked from the last verdict: met ☑, unmet ☒; the text wraps beside the bold id',
    withVerdict(REVIEW_POSITION, { seq: 51, at: VERDICT_BEFORE, criteria: { [SC1]: 'met', [SC2]: 'unmet' } }),
    EMPTY_REVIEW,
    async $ => {
      const ui = await mountReview($)
      expect((await ui.find({ key: 'sc-SC-001' }))?.props.label).toBe('☑')
      expect((await ui.find({ key: 'sc-SC-002' }))?.props.label).toBe('☒')
      expect((await ui.find({ key: 'sc-SC-001' }))?.props.plain).toBeFalsy()
      expect((await ui.find({ type: 'Text', text: 'SC-002' }))?.props.bold).toBe(true)
      const text = await ui.find({ type: 'Text', text: 'The parser keeps an empty field.' })
      expect(text?.text).toBe('The parser keeps an empty field.')
      expect(text?.props.wrap).toBe('wrap')
      await ui.unmount()
    },
  )

  reviewTest(
    'a tick made against the current verdict wins; one made against another verdict, or for another stream, does not',
    withVerdict(REVIEW_POSITION, { seq: 51, at: VERDICT_BEFORE, criteria: { [SC1]: 'unmet', [SC2]: 'unmet' } }),
    {
      ...EMPTY_REVIEW,
      ticks: [
        { stream: REVIEW_STREAM, criterion: SC1, override: { state: 'on', seq: must(eventSeq(51)) } },
        { stream: REVIEW_STREAM, criterion: SC2, override: { state: 'on', seq: must(eventSeq(40)) } },
        { stream: OTHER_STREAM, criterion: SC2, override: { state: 'on', seq: must(eventSeq(51)) } },
      ],
    },
    async $ => {
      const ui = await mountReview($)
      expect((await ui.find({ key: 'sc-SC-001' }))?.props.label).toBe('☑')
      expect((await ui.find({ key: 'sc-SC-002' }))?.props.label).toBe('☒')
      await ui.unmount()
    },
  )

  reviewTest('a press on a criterion asks for its tick', REVIEW_POSITION, EMPTY_REVIEW, async ($, pressed) => {
    const ui = await mountReview($)
    await ui.press({ key: 'sc-SC-002' })
    expect(pressed).toEqual(['tick SC-002'])
    await ui.unmount()
  })

  reviewTest('Accept and Kill name the round and the survivor; they are dim buttons, not plain', REVIEW_POSITION, stateOf([boardOf(2), boardOf(1)]), async ($, pressed) => {
    const ui = await mountReview($)
    for (const key of ['accept-0', 'kill-0']) {
      const button = await ui.find({ key })
      expect(button?.props.plain).toBeFalsy()
      expect(button?.props.dimColor).toBe(true)
    }
    await ui.press({ key: 'accept-0' })
    await ui.press({ key: 'kill-3' })
    expect(pressed).toEqual(['accept feat/example-stream:2 0', 'kill feat/example-stream:2 3'])
    await ui.unmount()
  })

  reviewTest(
    'a mark is drawn on its card in place of the buttons, and the card is no longer open',
    REVIEW_POSITION,
    stateOf([markSurvivor(markSurvivor(boardOf(), 0, 'accepted'), 1, 'killed')]),
    async $ => {
      const ui = await mountReview($)
      expect((await ui.find({ type: 'Text', text: '✓ accepted' }))?.props.color).toBe('success')
      expect((await ui.find({ type: 'Text', text: '✗ killed' }))?.props.color).toBe('error')
      expect(await ui.find({ key: 'accept-0' })).toBeUndefined()
      expect(await ui.find({ key: 'kill-1' })).toBeUndefined()
      expect(await ui.find({ key: 'accept-2' })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: 'unverified 1 · open 2' })).toBeDefined()
      await ui.unmount()
    },
  )

  reviewTest(
    'a finding with a folded state shows the state, not the buttons, and is not open',
    withDispositions(REVIEW_POSITION, {
      'src/api/handler.ts:42': { state: 'fixed', seq: 52, at: VERDICT_AFTER },
      './pkg/src/util/format.ts:?': { state: 'rejected', seq: 52, at: VERDICT_AFTER },
      'cache/index.ts:9': { state: 'deferred', seq: 52, at: VERDICT_AFTER },
    }),
    stateOf([boardOf(1, REVIEW_STREAM, ABSOLUTE_RETURN)]),
    async $ => {
      const ui = await mountReview($)
      expect((await ui.find({ type: 'Text', text: 'fixed' }))?.props.color).toBe('success')
      expect((await ui.find({ type: 'Text', text: 'rejected' }))?.props.color).toBe('error')
      const deferred = await ui.find({ type: 'Text', text: 'deferred' })
      expect(deferred?.props.dimColor).toBe(true)
      expect(deferred?.props.color).toBeUndefined()
      expect(await ui.find({ key: 'accept-0' })).toBeUndefined()
      expect(await ui.find({ key: 'kill-2' })).toBeUndefined()
      expect(await ui.find({ key: 'kill-3' })).toBeUndefined()
      // the refuters-died HIGH has neither a mark nor a state: its buttons stay
      expect(await ui.find({ key: 'accept-1' })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: 'unverified 1 · open 1' })).toBeDefined()
      await ui.unmount()
    },
  )

  reviewTest(
    'a card shows fixing in the warning colour in place of the buttons, and a fixing finding stays open',
    withDispositions(REVIEW_POSITION, {
      'src/api/handler.ts:42': { state: 'fixing', seq: 52, at: VERDICT_AFTER },
      'src/app.ts:126': { state: 'fixed', seq: 53, at: VERDICT_AFTER },
    }),
    stateOf([boardOf()]),
    async $ => {
      const ui = await mountReview($)
      expect((await ui.find({ type: 'Text', text: /^fixing$/ }))?.props.color).toBe('warning')
      expect((await ui.find({ type: 'Text', text: /^fixed$/ }))?.props.color).toBe('success')
      expect(await ui.find({ key: 'accept-0' })).toBeUndefined()
      expect(await ui.find({ key: 'accept-1' })).toBeUndefined()
      // fixing is open; fixed is not: two untouched cards and the fixing one
      expect(await ui.find({ type: 'Text', text: 'unverified 1 · open 3' })).toBeDefined()
      await ui.unmount()
    },
  )

  reviewTest(
    'a disposition keyed on another line of the same file reaches the card',
    withDispositions(REVIEW_POSITION, { 'src/app.ts:131': { state: 'deferred', seq: 52, at: VERDICT_AFTER } }),
    stateOf([boardOf()]),
    async $ => {
      const ui = await mountReview($)
      expect((await ui.find({ type: 'Text', text: /^deferred$/ }))?.props.dimColor).toBe(true)
      expect(await ui.find({ key: 'accept-1' })).toBeUndefined()
      expect(await ui.find({ key: 'accept-0' })).toBeDefined()
      await ui.unmount()
    },
  )

  reviewTest(
    'a state recorded before the board was captured is not drawn on it',
    withDispositions(REVIEW_POSITION, { 'src/api/handler.ts:42': { state: 'fixed', seq: 50, at: VERDICT_BEFORE } }),
    stateOf([boardOf()]),
    async $ => {
      const ui = await mountReview($)
      expect(await ui.find({ type: 'Text', text: /^fixed$/ })).toBeUndefined()
      expect(await ui.find({ key: 'accept-0' })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: 'unverified 1 · open 4' })).toBeDefined()
      await ui.unmount()
    },
  )

  reviewTest(
    'the cards read the folded state, not the verdict\'s own map',
    withVerdict(REVIEW_POSITION, { seq: 52, at: VERDICT_AFTER, dispositions: { 'src/api/handler.ts:42': 'fixed' } }),
    stateOf([boardOf()]),
    async $ => {
      const ui = await mountReview($)
      expect(await ui.find({ type: 'Text', text: /^fixed$/ })).toBeUndefined()
      expect(await ui.find({ key: 'accept-0' })).toBeDefined()
      await ui.unmount()
    },
  )

  reviewTest('two rounds: the newest open, the older folded behind its summary; presses open and fold', REVIEW_POSITION, stateOf([boardOf(2), boardOf(1)]), async ($, pressed) => {
    const ui = await mountReview($)
    expect((await ui.find({ key: 'round-feat/example-stream:2' }))?.props.label).toMatch(/^▾ round 2 · run \? · \d\d:\d\d$/)
    expect((await ui.find({ key: 'round-feat/example-stream:1' }))?.props.label).toMatch(/^▸ round 1 · run \? · \d\d:\d\d · 4 survivors$/)
    expect((await ui.findAll({ type: 'Text', text: COUNTS })).length).toBe(1)
    expect((await ui.findAll({ type: 'Text', text: 'SUCCESS CRITERIA' })).length).toBe(1)
    await ui.press({ key: 'round-feat/example-stream:1' })
    await ui.press({ key: 'round-feat/example-stream:2' })
    expect(pressed).toEqual(['open feat/example-stream:1', 'open folded'])
    await ui.unmount()
  })

  reviewTest(
    'the open round follows `open`: the round it names is open, the newest folds',
    REVIEW_POSITION,
    stateOf([boardOf(2), boardOf(1)], { kind: 'round', id: roundId({ stream: REVIEW_STREAM, round: 1 }) }),
    async $ => {
      const ui = await mountReview($)
      expect((await ui.find({ key: 'round-feat/example-stream:1' }))?.props.label).toMatch(/^▾ round 1 · /)
      expect((await ui.find({ key: 'round-feat/example-stream:2' }))?.props.label).toMatch(/^▸ round 2 · /)
      await ui.unmount()
    },
  )

  reviewTest('every round folded: no board body, the criteria stay', REVIEW_POSITION, stateOf([boardOf()], { kind: 'folded' }), async $ => {
    const ui = await mountReview($)
    expect((await ui.find({ key: 'round-feat/example-stream:1' }))?.props.label).toMatch(/^▸ round 1 · .* · 4 survivors$/)
    expect(await ui.find({ type: 'Text', text: COUNTS })).toBeUndefined()
    expect(await ui.find({ type: 'Text', text: '▎ BLOCKER' })).toBeUndefined()
    expect(await ui.find({ key: 'sc-SC-001' })).toBeDefined()
    await ui.unmount()
  })

  reviewTest('an aborted run: a warning under the counts', REVIEW_POSITION, stateOf([boardOf(1, REVIEW_STREAM, REVIEW_RETURN_ABORTED)]), async $ => {
    const ui = await mountReview($)
    expect((await ui.find({ type: 'Text', text: 'review aborted: no lens finder returned' }))?.props.color).toBe('warning')
    await ui.unmount()
  })

  reviewTest('at 60 columns a card body is two full-width lines, and the counts pack at their separators', REVIEW_POSITION, stateOf([boardOf()]), async $ => {
    const ui = await mountReview($, 'terminal', 60)
    expect((await ui.find({ type: 'Text', text: 'src/api/handler.ts:42' }))?.text).toBe('src/api/handler.ts:42')
    const summary = await ui.find({ type: 'Text', text: /^The handler writes/ })
    expect(summary?.text).toBe('The handler writes the record before the permission check runs.')
    expect(summary?.props.wrap).toBe('wrap')
    expect(await ui.find({ key: 'counts-0' })).toBeDefined()
    expect(await ui.find({ key: 'counts-1' })).toBeDefined()
    expect(await ui.find({ type: 'Text', text: /^found 9 · deduped 7/ })).toBeDefined()
    expect(await ui.find({ type: 'Text', text: /^\s*·/ })).toBeUndefined()
    // the LOW finding has the longest lens list: its meta is cut, the severity cell is not
    const meta = await ui.find({ type: 'Text', text: /^70% · not-targeted/ })
    expect(meta?.text.endsWith('…')).toBe(true)
    expect(meta?.props.wrap).toBe('truncate-end')
    const cells = (await ui.findAll({ type: 'Box', text: /^▎ BLOCKER$/ })).filter(box => typeof box.props.width === 'number')
    expect(cells.length).toBe(1)
    expect(cells[0]?.props.width).toBeGreaterThan('▎ BLOCKER'.length)
    await ui.unmount()
  })

  reviewTest('at 40 columns the header row holds the severity and both bracketed buttons', REVIEW_POSITION, stateOf([boardOf()]), async $ => {
    const ui = await mountReview($, 'terminal', 40)
    expect(await ui.find({ type: 'Text', text: '▎ BLOCKER' })).toBeDefined()
    expect(await ui.find({ key: 'accept-0' })).toBeDefined()
    expect(await ui.find({ key: 'kill-0' })).toBeDefined()
    // 40 − severity 10 − `[ Accept ] [ Kill ]` 19 − 2 leaves 9 cells for the meta
    const meta = await ui.find({ type: 'Text', text: /^95% / })
    expect(meta?.text.length).toBeLessThanOrEqual(9)
    expect(meta?.text.endsWith('…')).toBe(true)
    await ui.unmount()
  })
})

describe('review: the band segment and the counts', () => {
  test('boardFor: the newest round of the stream shown; a stream-less round counts for any; another stream\'s never', async () => {
    expect(boardFor(REVIEW_POSITION, EMPTY_REVIEW)).toBeNull()
    expect(boardFor(REVIEW_POSITION, stateOf([boardOf(1, OTHER_STREAM)]))).toBeNull()
    expect(boardFor(REVIEW_POSITION, stateOf([boardOf(1, OTHER_STREAM), boardOf(3), boardOf(2)]))?.round).toBe(3)
    expect(boardFor(REVIEW_POSITION, stateOf([boardOf(1, null)]))?.stream).toBeNull()
  })

  test('reviewSegment: `review N open` for the newest round, `review aborted`, else null', async () => {
    expect(reviewSegment(REVIEW_POSITION, EMPTY_REVIEW)).toBeNull()
    // a fixing finding is open
    const fixing = withDispositions(REVIEW_POSITION, { 'src/api/handler.ts:42': { state: 'fixing', seq: 52, at: VERDICT_AFTER } })
    expect(reviewSegment(fixing, stateOf([boardOf()]))).toBe('review 4 open')
    expect(reviewSegment(REVIEW_POSITION, stateOf([boardOf()]))).toBe('review 4 open')
    expect(reviewSegment(REVIEW_POSITION, stateOf([markSurvivor(boardOf(2), 0, 'killed'), boardOf(1)]))).toBe('review 3 open')
    expect(reviewSegment(REVIEW_POSITION, stateOf([boardOf(1, REVIEW_STREAM, REVIEW_RETURN_ABORTED)]))).toBe('review aborted')
  })

  test('openFindings: neither the user\'s mark nor a closed folded state; fixing stays open', async () => {
    const position = withDispositions(REVIEW_POSITION, { 'src/app.ts:126': { state: 'fixed', seq: 52, at: VERDICT_AFTER } })
    expect(openFindings(REVIEW_POSITION, boardOf())).toBe(4)
    expect(openFindings(position, markSurvivor(boardOf(), 0, 'accepted'))).toBe(2)
    const fixing = withDispositions(REVIEW_POSITION, { 'src/app.ts:126': { state: 'fixing', seq: 52, at: VERDICT_AFTER } })
    expect(openFindings(fixing, markSurvivor(boardOf(), 0, 'accepted'))).toBe(3)
  })

  test('reviewSegment with no board: `review N open` only while N folded findings are a live fixing; a stale one is not open', async () => {
    const golden = positionOf(POSITION_GOLDEN.dispositions)
    // the golden fixing (seq 3) predates the ready verdict (seq 7), which did not close it: stale, not open
    expect(golden.dispositions['src/other.py:?']?.state).toBe('fixing')
    expect(golden.lastVerdict?.verdict).toBe('ready')
    expect(reviewSegment(golden, EMPTY_REVIEW)).toBeNull()
    // a fixing recorded after the verdict is open
    const later = withDispositions(golden, { ...POSITION_GOLDEN.dispositions.dispositions, 'src/new.py:4': { state: 'fixing', seq: 9, at: '2026-10-01T11:30:00+00:00' } })
    expect(reviewSegment(later, EMPTY_REVIEW)).toBe('review 1 open')
    expect(summarySegments(later, EMPTY_REVIEW).at(-1)).toBe('review 1 open')
    // no verdict yet: every fixing counts
    expect(reviewSegment({ ...golden, lastVerdict: null }, EMPTY_REVIEW)).toBe('review 1 open')
    // a verdict and closed states only: no segment
    expect(reviewSegment(positionOf(POSITION_GOLDEN.flow), EMPTY_REVIEW)).toBeNull()
    // a board wins: the count is the board's
    expect(reviewSegment({ ...golden, stream: REVIEW_STREAM }, stateOf([boardOf()]))).toBe('review 4 open')
  })

  test('reviewCounts: the producer\'s counts in order, `?` for a count the return lacked, `open N` last when given', async () => {
    expect(reviewCounts(boardOf(), 4)).toBe(`${COUNTS} · unverified 1 · open 4`)
    expect(reviewCountSegments(boardOf(), null).at(-1)).toBe('unverified 1')
    const { found: _found, ...counts } = REVIEW_RETURN.counts
    const { coverage: _coverage, ...noCoverage } = { ...REVIEW_RETURN, counts }
    expect(reviewCountSegments(boardOf(1, REVIEW_STREAM, noCoverage), null)).toEqual([
      'found ?',
      'deduped 7',
      'candidates 5',
      'survivors 4',
      'killed 1',
      'below floor 2',
      'refuters ?/?',
      'unverified 1',
    ])
  })
})

/** The golden signals stream: its position, with the trace `position` prints. */
const SIGNALS = positionOf(POSITION_GOLDEN.signals)

/** The seqs the golden signals trace names: the verdict ranking's, the design ranking's, the deviation's. */
const SIGNALS_SEQ = {
  review: POSITION_GOLDEN.signals.trace.review_ranking.seq,
  design: POSITION_GOLDEN.signals.trace.design_ranking.seq,
  gap: POSITION_GOLDEN.signals.trace.signals_missing[0].seq,
}

describe('the trace (HUD ADR 0007)', () => {
  reviewTest('Review tab: READ FIRST lists the verdict\'s ranking in order, with its source and seq, above the rounds', SIGNALS, stateOf([boardOf(1, SIGNALS.stream)]), async $ => {
    const ui = await mountReview($)
    const head = `READ FIRST · graph · seq ${SIGNALS_SEQ.review} · fix · churn · fan-in`
    expect((await ui.find({ type: 'Text', text: head }))?.props.dimColor).toBe(true)
    expect(await ui.find({ type: 'Text', text: '1. src/golden.py  top · high · top' })).toBeDefined()
    const texts = (await ui.findAll({ type: 'Text', text: /^(READ FIRST|▾ round)/ })).map(t => t.text)
    expect(texts[0]).toBe(head)
    await ui.unmount()
  })

  reviewTest('Review tab: with no board yet, READ FIRST still shows, above the round the verdict gives', SIGNALS, EMPTY_REVIEW, async $ => {
    const ui = await mountReview($)
    expect(await ui.find({ type: 'Text', text: /^READ FIRST · graph/ })).toBeDefined()
    // the golden signals verdict recorded no round of its own: no round number (#129)
    expect(await ui.find({ type: 'Text', text: /^verdict not-ready · \d\d:\d\d$/ })).toBeDefined()
    expect(await ui.find({ type: 'Text', text: /^No review captured/ })).toBeUndefined()
    const texts = (await ui.findAll({ type: 'Text', text: /^(READ FIRST|verdict not-ready ·)/ })).map(t => t.text)
    expect(texts).toHaveLength(2)
    expect(texts[0]).toMatch(/^READ FIRST/)
    expect(texts[1]).toMatch(/^verdict not-ready · /)
    await ui.unmount()
  })

  const at = must(isoTime('2026-10-01T11:00:00+00:00'))
  const seq = must(eventSeq(9))
  reviewTest(
    'Review tab: unavailable signals say why; an unreadable ranking says so; a label with no value is -',
    { ...REVIEW_POSITION, trace: { ...EMPTY_TRACE, reviewRanking: { seq, at, ranking: { kind: 'Unavailable', reason: 'shallow' } } } },
    EMPTY_REVIEW,
    async $ => {
      const ui = await mountReview($)
      expect(await ui.find({ type: 'Text', text: 'READ FIRST · signals unavailable (shallow) · seq 9' })).toBeDefined()
      await ui.unmount()
    },
  )
  reviewTest('Review tab: an unreadable ranking is named, with no file', { ...REVIEW_POSITION, trace: { ...EMPTY_TRACE, reviewRanking: { seq, at, ranking: { kind: 'Unreadable' } } } }, EMPTY_REVIEW, async $ => {
    const ui = await mountReview($)
    expect(await ui.find({ type: 'Text', text: 'READ FIRST · ranking unreadable · seq 9' })).toBeDefined()
    expect(await ui.find({ type: 'Text', text: /^1\. / })).toBeUndefined()
    await ui.unmount()
  })
  reviewTest('Review tab: no ranking recorded, no READ FIRST line', REVIEW_POSITION, stateOf([boardOf()]), async $ => {
    const ui = await mountReview($)
    expect(await ui.find({ type: 'Text', text: /^READ FIRST/ })).toBeUndefined()
    await ui.unmount()
  })

  reviewTest(
    'Review tab: a ranking from a verdict older than the last one is marked as earlier',
    withVerdict({ ...REVIEW_POSITION, trace: { ...EMPTY_TRACE, reviewRanking: { seq, at, ranking: { kind: 'Ranked', source: 'graph', files: [] } } } }, { seq: 12, at }),
    EMPTY_REVIEW,
    async $ => {
      const ui = await mountReview($)
      expect(await ui.find({ type: 'Text', text: 'READ FIRST · graph · seq 9 · fix · churn · fan-in · from an earlier verdict' })).toBeDefined()
      await ui.unmount()
    },
  )
  reviewTest('Review tab: an empty unavailable reason draws no empty brackets', { ...REVIEW_POSITION, trace: { ...EMPTY_TRACE, reviewRanking: { seq, at, ranking: { kind: 'Unavailable', reason: '' } } } }, EMPTY_REVIEW, async $ => {
    const ui = await mountReview($)
    expect(await ui.find({ type: 'Text', text: 'READ FIRST · signals unavailable · seq 9' })).toBeDefined()
    await ui.unmount()
  })
  test('bucketsText: the three buckets bare, in the legend\'s order; a label with no value is -', async () => {
    expect(bucketsText({ path: 'src/golden.py', fix: 'top', churn: 'high', fanIn: null })).toBe('top · high · -')
  })

  test('cutHead: the tail kept, `…` at the front; whole segments first, then the end of the last one', async () => {
    expect(cutHead('shipgate-hud/hooks/register.tsx', 40)).toBe('shipgate-hud/hooks/register.tsx')
    expect(cutHead('shipgate-hud/hooks/register.tsx', 20)).toBe('…/hooks/register.tsx')
    expect(cutHead('shipgate-hud/hooks/register.tsx', 14)).toBe('…/register.tsx')
    expect(cutHead('shipgate-hud/hooks/register.tsx', 13)).toBe('…register.tsx')
    expect(cutHead('shipgate-hud/hooks/register.tsx', 8)).toBe('…ter.tsx')
    expect(cutHead('src/golden.py:12', 10)).toBe('…den.py:12')
    expect(cutHead('abc', 1)).toBe('…')
    expect(cutHead('abc', 0)).toBe('')
  })

  /** Three bucket tokens at a line's end, each whole. */
  const BUCKETS_AT_END = /(?:top|high|mid|low|-) · (?:top|high|mid|low|-) · (?:top|high|mid|low|-)$/

  /** Long paths, as a real ranking holds them, and one whose last segment alone is too wide for 40 columns. */
  const LONG_FILES = [
    { path: 'shipgate-hud/hooks/register.tsx', fix: 'top', churn: 'top', fanIn: 'low' },
    { path: 'shipgate/scripts/journal.py', fix: 'top', churn: 'top', fanIn: null },
    { path: 'src/components/an-extremely-long-component-file-name.tsx', fix: 'high', churn: 'high', fanIn: 'high' },
  ] as const

  test('rankedFileLines: one line at 120; at 40 the path\'s head is cut first; the buckets wrap, never cut', async () => {
    expect(LONG_FILES.map((file, index) => rankedFileLines(file, index, 120))).toEqual([
      ['1. shipgate-hud/hooks/register.tsx  top · top · low'],
      ['2. shipgate/scripts/journal.py  top · top · -'],
      ['3. src/components/an-extremely-long-component-file-name.tsx  high · high · high'],
    ])
    expect(LONG_FILES.map((file, index) => rankedFileLines(file, index, 40))).toEqual([
      ['1. …/hooks/register.tsx  top · top · low'],
      ['2. …/scripts/journal.py  top · top · -'],
      ['3. …tremely-long-component-file-name.tsx', '   high · high · high'],
    ])
    for (const width of [40, 60, 80, 120]) {
      for (const [index, file] of LONG_FILES.entries()) {
        const lines = rankedFileLines(file, index, width)
        expect(lines.every(line => [...line].length <= width)).toBe(true)
        expect(lines.at(-1)).toMatch(BUCKETS_AT_END)
        expect(lines.at(-1)?.endsWith(bucketsText(file))).toBe(true)
      }
    }
  })

  const LONG_RANKING = { seq: must(eventSeq(1172)), at, ranking: { kind: 'Ranked' as const, source: 'graph' as const, files: LONG_FILES } }
  const LONG_POSITION: Position = { ...REVIEW_POSITION, trace: { ...EMPTY_TRACE, reviewRanking: LONG_RANKING, designRanking: { ...LONG_RANKING, ranking: { ...LONG_RANKING.ranking, source: 'regex' as const } } } }

  /** The ranking block's lines as drawn: its head lines, then each numbered file line and its bucket line. */
  const rankingLines = async (ui: { findAll: (query: { type: 'Text'; text: RegExp }) => Promise<readonly { readonly text: string }[]> }, title: RegExp) =>
    (await ui.findAll({ type: 'Text', text: new RegExp(`${title.source}|^\\d+\\. |^ {3}(?:top|high|mid|low|-) · `) })).map(t => t.text)

  reviewTest('Review tab at 120 columns: the legend once in the head, each file on one line with bare buckets', LONG_POSITION, EMPTY_REVIEW, async $ => {
    const ui = await mountReview($, 'terminal', 120)
    expect(await rankingLines(ui, /^READ FIRST/)).toEqual([
      'READ FIRST · graph · seq 1172 · fix · churn · fan-in',
      '1. shipgate-hud/hooks/register.tsx  top · top · low',
      '2. shipgate/scripts/journal.py  top · top · -',
      '3. src/components/an-extremely-long-component-file-name.tsx  high · high · high',
    ])
    await ui.unmount()
  })

  reviewTest('Review tab at 40 columns: the head packs at its separators, the path\'s head is cut, the buckets wrap, none is cut', LONG_POSITION, EMPTY_REVIEW, async $ => {
    const ui = await mountReview($, 'terminal', 40)
    const lines = await rankingLines(ui, /^(READ FIRST|fix · churn · fan-in$)/)
    expect(lines).toEqual([
      'READ FIRST · graph · seq 1172',
      'fix · churn · fan-in',
      '1. …/hooks/register.tsx  top · top · low',
      '2. …/scripts/journal.py  top · top · -',
      '3. …tremely-long-component-file-name.tsx',
      '   high · high · high',
    ])
    expect(lines.every(line => [...line].length <= 40)).toBe(true)
    // no bucket is ever cut: no line ends in `…` after a bucket, every bucket line ends whole
    expect(lines.filter(line => / · /.test(line) && line.endsWith('…'))).toEqual([])
    await ui.unmount()
  })

  for (const [columns, expected] of [
    [120, ['RISK RANKING · regex · seq 1172 · fix · churn · fan-in', '1. shipgate-hud/hooks/register.tsx  top · top · low']],
    [40, ['RISK RANKING · regex · seq 1172', 'fix · churn · fan-in', '1. …/hooks/register.tsx  top · top · low']],
  ] as const) {
    test(`Design tab at ${columns} columns: RISK RANKING draws the same way as READ FIRST`, async ($, on) => {
      drawPane(on, bound(LONG_POSITION), { ...FRESH, tab: 'design' })
      const ui = await mountOwn($, PANE_DRAW, 'terminal', columns)
      const lines = await rankingLines(ui, /^(RISK RANKING|fix · churn · fan-in$)/)
      expect(lines.slice(0, expected.length)).toEqual([...expected])
      expect(lines.at(-1)).toMatch(BUCKETS_AT_END)
      await ui.unmount()
    })
  }

  reviewTest('Review tab: a canon finding carries the canon tag; a correctness one does not; a killed canon finding says canon', REVIEW_POSITION, stateOf([boardOf(1, REVIEW_STREAM, REVIEW_RETURN_CANON)]), async $ => {
    const ui = await mountReview($)
    const tags = await ui.findAll({ type: 'Text', text: /^canon$/ })
    expect(tags.length).toBe(1)
    expect(tags[0]?.props.color).toBe('suggestion')
    expect(await ui.find({ type: 'Text', text: '92% · not-targeted 0/0 · canon' })).toBeDefined()
    expect(await ui.find({ type: 'Text', text: '90% · held 0/2 · correctness' })).toBeDefined()
    expect(await ui.find({ type: 'Text', text: 'MEDIUM · canon · q=2/2' })).toBeDefined()
    await ui.unmount()
  })

  reviewTest('Review tab: at 40 columns a canon card keeps its severity, its tag and both buttons on one row', REVIEW_POSITION, stateOf([boardOf(1, REVIEW_STREAM, REVIEW_RETURN_CANON)]), async $ => {
    const ui = await mountReview($, 'terminal', 40)
    expect(await ui.find({ type: 'Text', text: /^canon$/ })).toBeDefined()
    expect(await ui.find({ key: 'accept-1' })).toBeDefined()
    expect(await ui.find({ key: 'kill-1' })).toBeDefined()
    await ui.unmount()
  })

  test('Design tab: the design\'s ranking under its ADRs', async ($, on) => {
    drawPane(on, bound(SIGNALS), { ...FRESH, tab: 'design' })
    const ui = await mountOwn($, PANE_DRAW)
    expect(await ui.find({ type: 'Text', text: `RISK RANKING · regex · seq ${SIGNALS_SEQ.design} · fix · churn · fan-in` })).toBeDefined()
    expect(await ui.find({ type: 'Text', text: '1. src/golden.py  top · high · -' })).toBeDefined()
    expect(await ui.find({ type: 'Text', text: '2. src/other.py  low · low · mid' })).toBeDefined()
    await ui.unmount()
  })

  test('Design tab: no ranking recorded, no ranking block', async ($, on) => {
    drawPane(on, bound(FLOW), { ...FRESH, tab: 'design' })
    const ui = await mountOwn($, PANE_DRAW)
    expect(await ui.find({ type: 'Text', text: /^RISK RANKING/ })).toBeUndefined()
    await ui.unmount()
  })

  test('Flow tab: a map that skipped its risk signals is one warning line, with the deviation\'s seq', async ($, on) => {
    drawPane(on, bound(SIGNALS), { ...FRESH, tab: 'flow' })
    const ui = await mountOwn($, PANE_DRAW)
    const line = await ui.find({ type: 'Text', text: `route-and-map: no risk signals recorded · signals-missing deviation seq ${SIGNALS_SEQ.gap}` })
    expect(line?.props.color).toBe('warning')
    await ui.unmount()
  })

  test('Flow tab: no gap, no line; two gaps name both seqs', async ($, on) => {
    drawPane(on, bound(FLOW), { ...FRESH, tab: 'flow' })
    const ui = await mountOwn($, PANE_DRAW)
    expect(await ui.find({ type: 'Text', text: /^route-and-map: no risk signals/ })).toBeUndefined()
    await ui.unmount()
    expect(signalsGapText([{ seq: must(eventSeq(3)), at }, { seq: must(eventSeq(8)), at }])).toBe('route-and-map: no risk signals recorded · signals-missing deviations seq 3, 8')
  })
})

describe('a stale fixing (HUD ADR 0008, amended): before a ready verdict, drawn dim as fixing?, never open', () => {
  const READY = withVerdict(REVIEW_POSITION, { seq: 60, at: VERDICT_AFTER, verdict: 'ready' })
  const NOT_READY = withVerdict(REVIEW_POSITION, { seq: 60, at: VERDICT_AFTER, verdict: 'not-ready', verdictCount: 2 })
  /** A folded `fixing` recorded by the event at `seq`, after the boards' capture. */
  const fixingAt = (seq: number): { readonly state: 'fixing'; readonly seq: number; readonly at: string } => ({ state: 'fixing', seq, at: VERDICT_AFTER })
  const STALE_KEY = 'src/api/handler.ts:42'
  const LIVE_KEY = 'src/app.ts:126'
  /** The ready verdict at seq 60: a fixing at seq 52 is stale, one at seq 61 is live. */
  const STALE_AND_LIVE = withDispositions(READY, { [STALE_KEY]: fixingAt(52), [LIVE_KEY]: fixingAt(61) })
  /** The not-ready verdict at seq 60 over a fixing at seq 52: a fix round follows, so it is live. */
  const BEFORE_NOT_READY = withDispositions(NOT_READY, { [STALE_KEY]: fixingAt(52) })

  test('isStaleFixing: a fixing before a ready verdict only', async () => {
    const entry = (state: FoldedDisposition['state'], seq: number): FoldedDisposition => ({ state, seq: must(eventSeq(seq)), at: must(isoTime(VERDICT_AFTER)), label: null })
    const ready = READY.lastVerdict
    const notReady = NOT_READY.lastVerdict
    expect(isStaleFixing(entry('fixing', 52), ready)).toBe(true)
    expect(isStaleFixing(entry('fixing', 61), ready)).toBe(false)
    expect(isStaleFixing(entry('fixing', 60), ready)).toBe(false)
    expect(isStaleFixing(entry('fixing', 52), notReady)).toBe(false)
    expect(isStaleFixing(entry('fixing', 52), null)).toBe(false)
    for (const state of ['fixed', 'rejected', 'deferred'] as const) expect(isStaleFixing(entry(state, 52), ready)).toBe(false)
    expect(drawnStateOf(entry('fixing', 52), ready)).toBe('fixing?')
    expect(drawnStateOf(entry('fixing', 61), ready)).toBe('fixing')
    expect(drawnStateOf(entry('fixed', 52), ready)).toBe('fixed')
  })

  test('the band with no board counts the live fixing only; a fixing before a not-ready verdict counts', async () => {
    expect(reviewSegment(STALE_AND_LIVE, EMPTY_REVIEW)).toBe('review 1 open')
    expect(reviewSegment(withDispositions(READY, { [STALE_KEY]: fixingAt(52) }), EMPTY_REVIEW)).toBeNull()
    expect(reviewSegment(BEFORE_NOT_READY, EMPTY_REVIEW)).toBe('review 1 open')
    expect(summarySegments(BEFORE_NOT_READY, EMPTY_REVIEW).at(-1)).toBe('review 1 open')
  })

  test('a board\'s open count leaves a stale fixing out; a live one, and one before a not-ready verdict, stay open', async () => {
    // four survivors: the stale fixing closes one, the live one stays open
    expect(openFindings(STALE_AND_LIVE, boardOf())).toBe(3)
    expect(reviewSegment(STALE_AND_LIVE, stateOf([boardOf()]))).toBe('review 3 open')
    expect(openFindings(withDispositions(READY, { [STALE_KEY]: fixingAt(61) }), boardOf())).toBe(4)
    expect(openFindings(BEFORE_NOT_READY, boardOf())).toBe(4)
  })

  reviewTest('a card draws a stale fixing dim as fixing?, a live one in the warning colour; the open count leaves the stale one out', STALE_AND_LIVE, stateOf([boardOf()]), async $ => {
    const ui = await mountReview($)
    const stale = await ui.find({ type: 'Text', text: /^fixing\?$/ })
    expect(stale?.props.dimColor).toBe(true)
    expect(stale?.props.color).not.toBe('warning')
    expect((await ui.find({ type: 'Text', text: /^fixing$/ }))?.props.color).toBe('warning')
    // neither card has buttons: each shows its folded state
    expect(await ui.find({ key: 'accept-0' })).toBeUndefined()
    expect(await ui.find({ key: 'accept-1' })).toBeUndefined()
    expect(await ui.find({ type: 'Text', text: 'unverified 1 · open 3' })).toBeDefined()
    await ui.unmount()
  })

  reviewTest('a card over a fixing before a not-ready verdict draws it live', BEFORE_NOT_READY, stateOf([boardOf()]), async $ => {
    const ui = await mountReview($)
    expect((await ui.find({ type: 'Text', text: /^fixing$/ }))?.props.color).toBe('warning')
    expect(await ui.find({ type: 'Text', text: /^fixing\?$/ })).toBeUndefined()
    expect(await ui.find({ type: 'Text', text: 'unverified 1 · open 4' })).toBeDefined()
    await ui.unmount()
  })

  for (const columns of [40, 120]) {
    reviewTest(
      `a stale card's state at ${columns} columns is drawn whole; the meta gives way to the width of fixing?`,
      withDispositions(READY, { [STALE_KEY]: fixingAt(52) }),
      stateOf([boardOf()]),
      async $ => {
        const ui = await mountReview($, 'terminal', columns)
        const cellsOfState = (await ui.findAll({ type: 'Box', text: /^fixing\?$/ })).filter(box => box.props.flexShrink === 0)
        expect(cellsOfState.length).toBe(1)
        // the other cards keep their buttons, which leave less room: every meta fits beside fixing?
        const room = columns - 10 - 'fixing?'.length - 2
        const metas = await ui.findAll({ type: 'Text', text: /^\d+% · / })
        expect(metas.length).toBe(4)
        expect(metas.every(meta => [...meta.text].length <= room)).toBe(true)
        // at 40 the stale card's meta is cut to exactly that room: the cell is as wide as the drawn text
        if (columns === 40) expect(metas.some(meta => meta.text.endsWith('…') && [...meta.text].length === room)).toBe(true)
        await ui.unmount()
      },
    )
  }

  reviewTest('the verdict-only round draws a stale fixing dim as fixing?, a live one in the warning colour', STALE_AND_LIVE, EMPTY_REVIEW, async $ => {
    const ui = await mountReview($)
    expect(await ui.find({ type: 'Text', text: `round 1 · verdict ready · ${at(VERDICT_AFTER)}` })).toBeDefined()
    expect(await ui.find({ type: 'Text', text: STALE_KEY })).toBeDefined()
    expect(await ui.find({ type: 'Text', text: LIVE_KEY })).toBeDefined()
    const stale = await ui.find({ type: 'Text', text: /^fixing\?$/ })
    expect(stale?.props.dimColor).toBe(true)
    expect(stale?.props.color).not.toBe('warning')
    expect((await ui.find({ type: 'Text', text: /^fixing$/ }))?.props.color).toBe('warning')
    await ui.unmount()
  })

  reviewTest('the verdict-only round draws a fixing before a not-ready verdict live', BEFORE_NOT_READY, EMPTY_REVIEW, async $ => {
    const ui = await mountReview($)
    expect((await ui.find({ type: 'Text', text: /^fixing$/ }))?.props.color).toBe('warning')
    expect(await ui.find({ type: 'Text', text: /^fixing\?$/ })).toBeUndefined()
    await ui.unmount()
  })

  reviewTest('the verdict-only round at 40 columns: a stale key is cut to the room fixing? leaves; the state is never cut', withDispositions(READY, { [`${'deep/'.repeat(30)}file.ts:7`]: fixingAt(52) }), EMPTY_REVIEW, async $ => {
    const ui = await mountReview($, 'terminal', 40)
    const deep = await ui.find({ type: 'Text', text: /^….*file\.ts:7$/ })
    expect([...(deep?.text ?? '')].length).toBeLessThanOrEqual(40 - 'fixing?'.length - 2)
    expect(await ui.find({ type: 'Text', text: /^fixing\?$/ })).toBeDefined()
    await ui.unmount()
  })
})

describe('views: the context line (HUD ADR 0012)', () => {
  /** The cap at shipgate's default, 500k. */
  const CAP: HandoffCap = { kind: 'Tokens', tokens: 500000 }
  const OFF_CAP: HandoffCap = { kind: 'Off' }
  const UNKNOWN: HandoffCap = { kind: 'Unknown' }
  /** A context of `tokens` in a 1M window. */
  const figuresOf = (tokens: number | null): ContextFigures => ({ tokens, window: 1000000 })
  /** A context of `tokens` in a model's context window of `window`. */
  const figuresIn = (tokens: number | null, window: number): ContextFigures => ({ tokens, window })
  /** The pane header with no usage window, as the line sync computes it. */
  const headerOf = (figures: ContextFigures, cap: HandoffCap) => paneHeaderOf(contextLineOf(figures, cap), {}, 0)

  // FR-007: rounded first, then written as k under a million and as M from a million
  for (const [tokens, label] of [
    [0, '0k'],
    [12.5, '0k'],
    [499, '0k'],
    [500, '1k'],
    [1000, '1k'],
    [200000, '200k'],
    [312345, '312k'],
    [999499, '999k'],
    [999500, '1M'],
    [999600, '1M'],
    [1000000, '1M'],
    [1049999, '1M'],
    [1050000, '1.1M'],
    [1200000, '1.2M'],
    [1960000, '2M'],
    [10500000, '10.5M'],
  ] as const) {
    test(`tokensLabel(${tokens}) is ${label}`, async () => {
      expect(tokensLabel(tokens)).toBe(label)
    })
  }

  test('tokensLabel is total over counts 0 or more: k for less than 999,500, else M with at most one decimal, each within its rounding', async () => {
    const near = int(0, 2000000)
    const far = int(0, 10000000000)
    forAll(20261208, 1000, rng => (bool(rng) ? near(rng) : far(rng)), tokens => {
      const label = tokensLabel(tokens)
      const k = /^(\d+)k$/.exec(label)
      const m = /^(\d+(?:\.\d)?)M$/.exec(label)
      if (tokens < 999500) return k !== null && Math.abs(tokens / 1000 - Number(k[1])) <= 0.5
      return m !== null && Math.abs(tokens / 1000000 - Number(m[1])) <= 0.05
    })
  })

  // 0.14.1 (HUD ADR 0012, amendment of 2026-12-13): the model's context window is read, never shown
  test('contextLineOf shows no window part: the context part, then the cap part when there is a cap, and the same line for any model\'s context window', async () => {
    const tokensGen = orNull(int(0, 3000000))
    const windowGen = int(1, 2000000)
    const capGen: Gen<HandoffCap> = rng => pick<HandoffCap>([CAP, OFF_CAP, UNKNOWN, { kind: 'Tokens', tokens: int(1, 2000000)(rng) }])(rng)
    forAll(20261213, 1000, rng => ({ tokens: tokensGen(rng), windows: [windowGen(rng), windowGen(rng)] as const, cap: capGen(rng) }), ({ tokens, windows, cap }) => {
      // full figures as the state holds them: the line must not change with the model's context window
      const line = contextLineOf(figuresIn(tokens, windows[0]), cap)
      const parts = line === null ? [] : line.text.split(' · ')
      return (
        line !== null &&
        !/window/.test(line.text) &&
        parts.length === (cap.kind === 'Tokens' ? 2 : 1) &&
        /^context /.test(parts[0] ?? '') &&
        (cap.kind !== 'Tokens' || /^(past )?cap /.test(parts[1] ?? '')) &&
        JSON.stringify(contextLineOf(figuresIn(tokens, windows[1]), cap)) === JSON.stringify(line)
      )
    })
  })

  test('no figures: no line, whatever the cap', async () => {
    for (const cap of [CAP, OFF_CAP, UNKNOWN]) expect(contextLineOf(null, cap)).toBeNull()
  })

  // FR-001 to FR-004: each form, and isPast on the raw numbers (context >= cap, as shipgate's nudge)
  for (const [name, figures, cap, text, isPast] of [
    ['under the cap', figuresOf(312345), CAP, 'context 312k · cap 500k', false],
    ['one token under the cap, its label equal to the cap\'s', figuresOf(499999), CAP, 'context 500k · cap 500k', false],
    ['at the cap', figuresOf(500000), CAP, 'context 500k · past cap 500k', true],
    ['past the cap', figuresOf(612000), CAP, 'context 612k · past cap 500k', true],
    ['the cap off', figuresOf(312345), OFF_CAP, 'context 312k', false],
    ['the cap off, a context past any cap', figuresOf(2000000), OFF_CAP, 'context 2M', false],
    ['an older shipgate (the cap unknown)', figuresOf(612000), UNKNOWN, 'context 612k', false],
    ['no response yet in the live window', figuresOf(null), CAP, 'context - · cap 500k', false],
    ['no response yet, the cap off', figuresOf(null), OFF_CAP, 'context -', false],
    ['no response yet, the cap unknown', figuresOf(null), UNKNOWN, 'context -', false],
    ['a model whose context window is 200k: no window part', figuresIn(150000, 200000), CAP, 'context 150k · cap 500k', false],
  ] as const) {
    test(`contextLineOf, ${name}: ${text}`, async () => {
      expect(contextLineOf(figures, cap)).toEqual({ text, isPast })
    })
  }

  // FR-006 (amended by #141): the pane's header shows the line in every view but Off, in the warning colour past the cap
  for (const [name, figures, text, color] of [
    ['under the cap', figuresOf(312345), 'context 312k · cap 500k', 'text'],
    ['past the cap', figuresOf(612000), 'context 612k · past cap 500k', 'warning'],
    ['no response yet', figuresOf(null), 'context - · cap 500k', 'text'],
  ] as const) {
    test(`the pane header over a bound view, ${name}: the line, coloured ${color}, above the timeline`, async ($, on) => {
      drawPane(on, bound(FLOW), { ...FRESH, header: headerOf(figures, CAP) })
      const ui = await mountOwn($, PANE_DRAW)
      expect((await ui.find({ type: 'Text', text }))?.props.color).toBe(color)
      const order = (await ui.findAll({ type: 'Text', text: /^(context | IMP ● )/ })).map(t => t.text)
      expect(order).toEqual([text, ' IMP ● '])
      await ui.unmount()
    })
  }

  test('the pane header with the cap off: the line with no cap part', async ($, on) => {
    drawPane(on, bound(FLOW), { ...FRESH, header: headerOf(figuresOf(312345), OFF_CAP) })
    const ui = await mountOwn($, PANE_DRAW)
    expect(await ui.find({ type: 'Text', text: 'context 312k' })).toBeDefined()
    await ui.unmount()
  })

  for (const view of [
    { kind: 'Unbound', nearby: [] },
    { kind: 'NoJournalScript' },
    { kind: 'Outdated', sign: { kind: 'MissingTrace' } },
    { kind: 'Failed', failure: { kind: 'Truncated' }, stale: null },
    { kind: 'Failed', failure: { kind: 'Truncated' }, stale: FLOW },
  ] as const) {
    test(`the pane header over ${view.kind}${view.kind === 'Failed' ? (view.stale === null ? ' with no stale position' : ' with a stale position') : ''}: the line, then the view's own pane`, async ($, on) => {
      drawPane(on, view, { ...FRESH, header: headerOf(figuresOf(612000), CAP) })
      const ui = await mountOwn($, PANE_DRAW)
      expect((await ui.find({ type: 'Text', text: 'context 612k · past cap 500k' }))?.props.color).toBe('warning')
      await ui.unmount()
    })
  }

  test('the pane header and a newer sidecar: the line first, then the warning, then the view', async ($, on) => {
    drawPane(on, bound(FLOW), { ...FRESH, sidecarVersion: 3, header: headerOf(figuresOf(312345), CAP) })
    const ui = await mountOwn($, PANE_DRAW)
    const order = (await ui.findAll({ type: 'Text', text: /^(context |\.claude\/shipgate\.json declares| IMP ● )/ })).map(t => t.text)
    expect(order).toEqual(['context 312k · cap 500k', sidecarVersionText(3), ' IMP ● '])
    await ui.unmount()
  })

  test('Off draws no header, even with figures', async ($, on) => {
    drawPane(on, { kind: 'Off' }, { ...FRESH, header: headerOf(figuresOf(612000), CAP) })
    const ui = await mountOwn($, PANE_DRAW)
    expect(await ui.find({ type: 'Text', text: /^context / })).toBeUndefined()
    expect(await ui.find({ type: 'Text', text: 'No shipgate journal found in this project.' })).toBeDefined()
    await ui.unmount()
  })

  test('no header draws no header line over a bound view', async ($, on) => {
    drawPane(on, bound(FLOW), FRESH)
    const ui = await mountOwn($, PANE_DRAW)
    expect(await ui.find({ type: 'Text', text: /^context / })).toBeUndefined()
    expect(await ui.find({ key: 'tab-flow' })).toBeDefined()
    await ui.unmount()
  })
})

describe('views: the usage windows and the line under the prompt (HUD ADR 0013)', () => {
  const CAP: HandoffCap = { kind: 'Tokens', tokens: 500000 }
  const OFF_CAP: HandoffCap = { kind: 'Off' }
  const UNKNOWN: HandoffCap = { kind: 'Unknown' }
  const figuresOf = (tokens: number | null): ContextFigures => ({ tokens, window: 1000000 })
  /** Local times, so each case reads the same in every time zone. Fri 11 Dec 2026, 22:30. */
  const local = (day: number, hours: number, minutes: number): number => new Date(2026, 11, day, hours, minutes).getTime()
  const NOW = local(11, 22, 30)
  const reading = (percent: number, resetsAt: number | null = null): UsageReading => ({ percent, resetsAt })
  /** The header as the line sync computes it: the context line built once, then the windows. */
  const headerOf = (figures: ContextFigures | null, cap: HandoffCap, windows: UsageWindows) => paneHeaderOf(contextLineOf(figures, cap), windows, NOW)

  // FR-002 to FR-004, FR-007, FR-008: one window's part
  for (const [name, kind, read, part] of [
    ['5h with its reset today', 'FiveHour', reading(62, local(11, 23, 45)), '5h 62% (resets 23:45)'],
    ['5h with its reset past midnight: still the time only', 'FiveHour', reading(62, local(12, 1, 10)), '5h 62% (resets 01:10)'],
    ['5h with no reset', 'FiveHour', reading(62), '5h 62%'],
    ['7d: the share only, never a reset', 'SevenDay', reading(15, local(17, 9, 5)), '7d 15%'],
    ['7d with no reset', 'SevenDay', reading(15), '7d 15%'],
    ['spend with its reset today', 'SpendLimit', reading(40, local(11, 23, 45)), 'spend 40% (resets 23:45)'],
    ['spend with its reset 1 day ahead', 'SpendLimit', reading(40, local(12, 1, 10)), 'spend 40% (resets Sat 01:10)'],
    ['spend with its reset 6 days ahead', 'SpendLimit', reading(40, local(17, 9, 5)), 'spend 40% (resets Thu 09:05)'],
    ['spend with its reset 7 days ahead', 'SpendLimit', reading(40, local(18, 1, 10)), 'spend 40% (resets Dec 18 01:10)'],
    ['spend with its reset in the next year', 'SpendLimit', reading(40, new Date(2027, 0, 2, 8, 0).getTime()), 'spend 40% (resets Jan 2 08:00)'],
    ['spend past 100 keeps its number', 'SpendLimit', reading(104.2), 'spend 104%'],
    ['a share rounded down', 'FiveHour', reading(99.6), '5h 99%'],
    ['a full window', 'FiveHour', reading(100, local(12, 1, 10)), '5h 100% (resets 01:10)'],
    ['a share of 0', 'FiveHour', reading(0), '5h 0%'],
    ['a fraction under 1', 'SevenDay', reading(0.4), '7d 0%'],
    ['5h whose reset has passed', 'FiveHour', reading(62, local(11, 22, 29)), '5h -'],
    ['5h whose reset is now', 'FiveHour', reading(62, NOW), '5h -'],
    ['7d whose reset has passed', 'SevenDay', reading(15, local(10, 9, 0)), '7d -'],
    ['spend whose reset has passed', 'SpendLimit', reading(40, local(11, 1, 0)), 'spend -'],
  ] as const satisfies readonly (readonly [string, UsageKind, UsageReading, string])[]) {
    test(`usagePartOf, ${name}: ${part}`, async () => {
      expect(usagePartOf(kind, read, NOW)).toBe(part)
    })
  }

  // FR-001, FR-002 (the order), FR-006, FR-009: the pane header
  for (const [name, figures, cap, windows, text, isWarning] of [
    ['under the cap, 5h and 7d', figuresOf(312345), CAP, { FiveHour: reading(62, local(12, 1, 10)), SevenDay: reading(15, local(17, 9, 5)) }, 'context 312k · cap 500k · 5h 62% (resets 01:10) · 7d 15%', false],
    ['all three kinds, in the fixed order', figuresOf(312345), CAP, { SpendLimit: reading(40), SevenDay: reading(15), FiveHour: reading(62) }, 'context 312k · cap 500k · 5h 62% · 7d 15% · spend 40%', false],
    ['past the cap', figuresOf(612000), CAP, { FiveHour: reading(62) }, 'context 612k · past cap 500k · 5h 62%', true],
    ['at the cap', figuresOf(500000), CAP, {}, 'context 500k · past cap 500k', true],
    ['a full 5h window under the cap', figuresOf(312345), CAP, { FiveHour: reading(100) }, 'context 312k · cap 500k · 5h 100%', true],
    ['a full 7d window', figuresOf(312345), OFF_CAP, { FiveHour: reading(3), SevenDay: reading(100) }, 'context 312k · 5h 3% · 7d 100%', true],
    ['an exceeded spend limit', figuresOf(312345), UNKNOWN, { SpendLimit: reading(104.2) }, 'context 312k · spend 104%', true],
    ['a share of 99.6 is not full', figuresOf(312345), CAP, { FiveHour: reading(99.6) }, 'context 312k · cap 500k · 5h 99%', false],
    ['a full window whose reset passed is not full', figuresOf(312345), CAP, { FiveHour: reading(100, local(11, 20, 0)) }, 'context 312k · cap 500k · 5h -', false],
    ['no window: no usage part, never 0%', figuresOf(312345), CAP, {}, 'context 312k · cap 500k', false],
    ['no response yet, with windows', figuresOf(null), CAP, { FiveHour: reading(62) }, 'context - · cap 500k · 5h 62%', false],
    ['windows with no context figures: the usage parts alone', null, CAP, { FiveHour: reading(62), SevenDay: reading(15) }, '5h 62% · 7d 15%', false],
    ['a passed reset', figuresOf(312345), CAP, { FiveHour: reading(62, local(11, 20, 0)) }, 'context 312k · cap 500k · 5h -', false],
  ] as const satisfies readonly (readonly [string, ContextFigures | null, HandoffCap, UsageWindows, string, boolean])[]) {
    test(`paneHeaderOf, ${name}: ${text}`, async () => {
      expect(headerOf(figures, cap, windows)).toEqual({ text, isWarning })
    })
  }

  test('paneHeaderOf: no context line and no window give no header', async () => {
    expect(paneHeaderOf(null, {}, NOW)).toBeNull()
  })

  // FR-010: the line under the prompt shows only at or past the cap, with the 0.13.0 text and no usage part
  for (const [name, figures, cap, text] of [
    ['under the cap', figuresOf(312345), CAP, null],
    ['one token under the cap', figuresOf(499999), CAP, null],
    ['at the cap', figuresOf(500000), CAP, 'context 500k · past cap 500k'],
    ['past the cap', figuresOf(612000), CAP, 'context 612k · past cap 500k'],
    ['the cap off', figuresOf(2000000), OFF_CAP, null],
    ['the cap unknown', figuresOf(612000), UNKNOWN, null],
    ['no response yet', figuresOf(null), CAP, null],
    ['no figures', null, CAP, null],
  ] as const satisfies readonly (readonly [string, ContextFigures | null, HandoffCap, string | null])[]) {
    test(`promptLineOf, ${name}: ${text ?? 'no line'}`, async () => {
      expect(promptLineOf(contextLineOf(figures, cap))).toBe(text)
    })
  }

  for (const [name, isWarning, color] of [
    ['no warning', false, 'text'],
    ['a warning', true, 'warning'],
  ] as const) {
    test(`the pane draws the header with ${name} in the ${color} colour, above the timeline`, async ($, on) => {
      const text = 'context 312k · cap 500k · 5h 100% (resets 01:10) · 7d 15%'
      drawPane(on, bound(FLOW), { ...FRESH, header: { text, isWarning } })
      const ui = await mountOwn($, PANE_DRAW)
      expect((await ui.find({ type: 'Text', text }))?.props.color).toBe(color)
      const order = (await ui.findAll({ type: 'Text', text: /^(context | IMP ● )/ })).map(t => t.text)
      expect(order).toEqual([text, ' IMP ● '])
      await ui.unmount()
    })
  }
})
