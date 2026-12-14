import { describe, expect, test } from 'claude-code/testing'

import {
  DEFAULT_HOMES,
  EMPTY_TRACE,
  MIN_SHIPGATE_VERSION,
  type PositionDoc,
  type StatusBrief,
  decodePosition,
  decodeSidecarHomes,
  KNOWN_SIDECAR_VERSION,
  contextFiguresOf,
  declaresNoJournal,
  decodeStatus,
  failureText,
  hasPositionMarker,
  hasStatusMarker,
  outdatedText,
  rankingOf,
  sidecarVersionOf,
  usageWindowsOf,
} from '../hooks/journal'
import { parseJson } from '../hooks/json'
import { recordOf } from '../hooks/json'
import type { ReadFailure, ShapeError } from '../types'
import { SIDECAR, olderStatus } from './fixtures'
import { POSITION_GOLDEN, STATUS_GOLDEN, STATUS_GOLDEN_WITHOUT_HANDOFF } from './fixtures.journal'
import { SIDECAR_CASES } from './fixtures.sidecar'

/** A golden document decoded; a thrown error naming the path when it does not decode (the test fails there). */
const statusOf = (raw: unknown): StatusBrief => {
  const decoded = decodeStatus(raw)
  if (!decoded.ok) throw new Error(`status does not decode: ${JSON.stringify(decoded.error)}`)
  return decoded.value
}

const positionOf = (raw: unknown): PositionDoc => {
  const decoded = decodePosition(raw)
  if (!decoded.ok) throw new Error(`position does not decode: ${JSON.stringify(decoded.error)}`)
  return decoded.value
}

/** A raw folded entry's label as the decoder must read it: absent (a shipgate 0.21.0 journal.py) is null. */
const labelOf = (entry: object): unknown => ('label' in entry ? entry.label : null)

/** Where a document that must not decode stopped (a `BadShape`'s error); null when it decoded or was read as `Outdated`. */
const statusError = (raw: unknown): ShapeError | null => {
  const decoded = decodeStatus(raw)
  return decoded.ok || decoded.error.kind !== 'BadShape' ? null : decoded.error.error
}

const positionError = (raw: unknown): ShapeError | null => {
  const decoded = decodePosition(raw)
  return decoded.ok || decoded.error.kind !== 'BadShape' ? null : decoded.error.error
}

const ALL = STATUS_GOLDEN.all
const FLOW = POSITION_GOLDEN.flow
/** The golden `all` brief with its first feature replaced. */
const withFirstFeature = (feature: Record<string, unknown>): Record<string, unknown> => ({ ...ALL, features: [feature, ...ALL.features.slice(1)] })
const FIRST = ALL.features[0]

describe('journal: decodeStatus', () => {
  for (const [scenario, raw] of Object.entries(STATUS_GOLDEN)) {
    test(`the golden ${scenario} brief decodes, its streams and its matches as journal.py printed them`, async () => {
      const brief = statusOf(raw)
      expect(brief.features.map(feature => feature.stream)).toEqual(raw.features.map(feature => feature.stream))
      expect(brief.sessionMatch).toBe(raw.session_match)
      expect(brief.branchMatch).toBe(raw.branch_match)
      expect(brief.nestedMatches).toEqual(raw.nested_matches)
      expect(brief.features.map(feature => feature.lifecycle)).toEqual(raw.features.map(feature => feature.lifecycle))
    })
  }

  test('each feature: lifecycle, current (null for a stream with no phase), the newest event time and publish', async () => {
    const byStream = new Map(statusOf(ALL).features.map(feature => [String(feature.stream), feature] as const))
    expect(byStream.get('feature/golden-flow')).toEqual({
      stream: 'feature/golden-flow',
      lifecycle: 'live',
      current: { phase: 'implement', enteredAt: '2026-10-01T11:53:00+00:00', isImplied: false },
      lastEventAt: '2026-10-01T11:55:00+00:00',
      publish: { kind: 'authorized', by: 'gate-decision', seq: 42, at: '2026-10-01T11:55:00+00:00' },
      kind: 'work',
    })
    expect(byStream.get('feature/golden-started')?.current).toBeNull()
    expect(byStream.get('feature/golden-named')?.current?.isImplied).toBe(true)
    expect(byStream.get('feature/golden-done')?.lifecycle).toBe('terminal')
    expect(byStream.get('feature/golden-dormant')?.lifecycle).toBe('dormant')
    expect(byStream.get('epic-golden')?.publish).toEqual({ kind: 'held' })
    // H1: the per-stream match flags are not part of the decoded feature; the top-level names decide
    expect(Object.keys(byStream.get('epic-golden') ?? {}).sort()).toEqual(['current', 'kind', 'lastEventAt', 'lifecycle', 'publish', 'stream'])
  })

  test('the top-level matches: the session, the branch, the one live nested stream, two nested streams binding none', async () => {
    expect(statusOf(STATUS_GOLDEN.session).sessionMatch).toBe('epic-golden')
    // shipgate 0.19.0: a session whose only write is a `--actor user` row binds through its `recorded_by`
    expect(statusOf(STATUS_GOLDEN.session_user)).toMatchObject({ sessionMatch: 'feature/golden-user', branchMatch: null })
    expect(statusOf(STATUS_GOLDEN.branch).branchMatch).toBe('feature/golden-flow')
    expect(statusOf(STATUS_GOLDEN.nested_one)).toMatchObject({ branchMatch: 'fix/7-golden-nested', nestedMatches: ['fix/7-golden-nested'] })
    expect(statusOf(STATUS_GOLDEN.nested_two)).toMatchObject({ branchMatch: null, nestedMatches: ['fix/7-golden-nested', 'feature/golden-flow'] })
  })

  test('a stream with no event has no newest event time', async () => {
    expect(statusOf(withFirstFeature({ ...FIRST, last_event: null })).features[0]?.lastEventAt).toBeNull()
  })

  /** A brief's streams and matches: every key but the cap. */
  const streamsOf = (brief: StatusBrief) => ({ features: brief.features, sessionMatch: brief.sessionMatch, branchMatch: brief.branchMatch, nestedMatches: brief.nestedMatches })

  // pin of today's decoder (#85): it reads no `settings` key; the cap (HUD ADR 0012) reads
  // `settings.handoff.tokens` only, so each brief below decodes the same before and after it
  for (const [name, settings] of [
    ['no settings map', undefined],
    ['an empty settings map', {}],
    ['values of types no shipgate prints, and an unknown key', { autonomy: 7, writing_style: null, code_graph: [], 'orchestration.review': { value: false }, unknown_key: 'x' }],
    ['a handoff entry with no tokens key, as shipgate before 0.56.0 prints a bad value', { ...ALL.settings, handoff: { value: 'lots', source: 'project', path: '.claude/shipgate.json', problem: 'not a size' } }],
  ] as const) {
    test(`pin: the settings map is not read: ${name} decodes to the same streams and matches`, async () => {
      expect(streamsOf(statusOf({ ...ALL, settings }))).toEqual(streamsOf(statusOf(ALL)))
    })
  }

  // a missing or mistyped key is a shape error naming its path, never a default
  for (const [name, raw, path] of [
    ['not an object', [], '$'],
    ['null', null, '$'],
    ['features renamed', { ...ALL, features: undefined, streams: ALL.features }, '$.features'],
    ['a feature that is no object', { ...ALL, features: ['epic-golden'] }, '$.features[0]'],
    ['stream renamed', withFirstFeature({ ...FIRST, stream: undefined, name: FIRST.stream }), '$.features[0].stream'],
    ['an empty stream name', withFirstFeature({ ...FIRST, stream: '' }), '$.features[0].stream'],
    ['lifecycle renamed', withFirstFeature({ ...FIRST, lifecycle: undefined, life_cycle: 'live' }), '$.features[0].lifecycle'],
    ['a lifecycle outside the vocabulary', withFirstFeature({ ...FIRST, lifecycle: 'asleep' }), '$.features[0].lifecycle'],
    ['current missing', withFirstFeature({ ...FIRST, current: undefined }), '$.features[0].current'],
    ['current.implied of another type', withFirstFeature({ ...FIRST, current: { ...FIRST.current, implied: 'no' } }), '$.features[0].current.implied'],
    ['current.phase outside the phases', withFirstFeature({ ...FIRST, current: { ...FIRST.current, phase: 'deploy' } }), '$.features[0].current.phase'],
    ['current.entered_at no time', withFirstFeature({ ...FIRST, current: { ...FIRST.current, entered_at: 'soon' } }), '$.features[0].current.entered_at'],
    ['last_event missing', withFirstFeature({ ...FIRST, last_event: undefined }), '$.features[0].last_event'],
    ['last_event.ts missing', withFirstFeature({ ...FIRST, last_event: { seq: 30, type: 'phase-entered' } }), '$.features[0].last_event.ts'],
    ['publish missing', withFirstFeature({ ...FIRST, publish: undefined }), '$.features[0].publish'],
    ['publish of another kind', withFirstFeature({ ...FIRST, publish: { kind: 'maybe' } }), '$.features[0].publish.kind'],
    ['an authorization with no seq', withFirstFeature({ ...FIRST, publish: { kind: 'authorized', by: 'review-verdict', at: '2026-10-01T11:55:00+00:00' } }), '$.features[0].publish.seq'],
    ['an authorization by another event', withFirstFeature({ ...FIRST, publish: { kind: 'authorized', by: 'mr-opened', seq: 3, at: '2026-10-01T11:55:00+00:00' } }), '$.features[0].publish.by'],
    ['session_match missing', { ...ALL, session_match: undefined }, '$.session_match'],
    ['branch_match of another type', { ...ALL, branch_match: 7 }, '$.branch_match'],
    ['nested_matches null', { ...ALL, nested_matches: null }, '$.nested_matches'],
    ['a nested match that is no stream name', { ...ALL, nested_matches: [''] }, '$.nested_matches[0]'],
  ] as const) {
    test(`a shape error at ${path}: ${name}`, async () => {
      expect(statusError(raw)?.path).toBe(path)
    })
  }

  // H1: a top-level match must name a stream the brief lists
  test('a session or branch match naming a stream absent from features is a shape error at that key', async () => {
    expect(statusError({ ...ALL, session_match: 'feature/not-listed' })?.path).toBe('$.session_match')
    expect(statusError({ ...ALL, branch_match: 'feature/not-listed' })?.path).toBe('$.branch_match')
    expect(statusError({ ...STATUS_GOLDEN.branch, features: STATUS_GOLDEN.branch.features.slice(1) })?.path).toBe('$.branch_match')
  })

  test('a shape error says what was expected', async () => {
    expect(statusError(withFirstFeature({ ...FIRST, lifecycle: 'asleep' }))?.expected).toMatch(/live.*dormant.*terminal/)
  })
})

describe('journal: the handoff cap (HUD ADR 0012)', () => {
  /** The golden `all` brief with its `settings.handoff` entry replaced (undefined: no entry). */
  const withHandoff = (handoff: unknown): Record<string, unknown> => ({ ...ALL, settings: { ...ALL.settings, handoff } })
  /** The golden `all` brief's handoff entry with its `tokens` replaced. */
  const withTokens = (tokens: unknown): Record<string, unknown> => withHandoff({ ...ALL.settings.handoff, tokens })

  for (const [scenario, raw] of Object.entries(STATUS_GOLDEN)) {
    test(`the golden ${scenario} brief carries the default cap as journal.py printed it: Tokens 500000`, async () => {
      expect(raw.settings.handoff.tokens).toBe(500000)
      expect(statusOf(raw).cap).toEqual({ kind: 'Tokens', tokens: 500000 })
    })
  }

  test('the golden brief of a shipgate before settings.handoff decodes, with the cap Unknown', async () => {
    expect(statusOf(STATUS_GOLDEN_WITHOUT_HANDOFF).cap).toEqual({ kind: 'Unknown' })
  })

  test('tokens null is Off: the handoff setting is off', async () => {
    expect(statusOf(withTokens(null)).cap).toEqual({ kind: 'Off' })
  })

  test('an absent settings map, an absent handoff entry, or a handoff entry with no tokens key is Unknown, and the brief decodes', async () => {
    const { tokens: _gone, ...noTokens } = ALL.settings.handoff
    expect(statusOf({ ...ALL, settings: undefined }).cap).toEqual({ kind: 'Unknown' })
    expect(statusOf(withHandoff(undefined)).cap).toEqual({ kind: 'Unknown' })
    expect(statusOf(withHandoff({ ...noTokens, problem: 'not a size' })).cap).toEqual({ kind: 'Unknown' })
  })

  test('any integer above 0 is the cap, with no upper bound: a silly setting never fails the brief', async () => {
    for (const tokens of [1, 10000, 300000, 1000000, 2 ** 53 + 2, 1e20]) expect(statusOf(withTokens(tokens)).cap).toEqual({ kind: 'Tokens', tokens })
  })

  for (const [name, raw, path] of [
    ['tokens as text', withTokens('500k'), '$.settings.handoff.tokens'],
    ['tokens as digits in text', withTokens('500000'), '$.settings.handoff.tokens'],
    ['tokens 0', withTokens(0), '$.settings.handoff.tokens'],
    ['tokens negative', withTokens(-500000), '$.settings.handoff.tokens'],
    ['tokens a fraction', withTokens(1.5), '$.settings.handoff.tokens'],
    ['tokens a boolean', withTokens(true), '$.settings.handoff.tokens'],
    ['tokens an object', withTokens({ value: 500000 }), '$.settings.handoff.tokens'],
    ['tokens a list', withTokens([500000]), '$.settings.handoff.tokens'],
    ['tokens infinite', withTokens(Number.POSITIVE_INFINITY), '$.settings.handoff.tokens'],
    ['tokens not a number', withTokens(Number.NaN), '$.settings.handoff.tokens'],
    ['a handoff entry that is text', withHandoff('500k'), '$.settings.handoff'],
    ['a handoff entry that is null', withHandoff(null), '$.settings.handoff'],
    ['a handoff entry that is a list', withHandoff([]), '$.settings.handoff'],
    ['a settings map that is text', { ...ALL, settings: 'handoff' }, '$.settings'],
    ['a settings map that is null', { ...ALL, settings: null }, '$.settings'],
    ['a settings map that is a list', { ...ALL, settings: [] }, '$.settings'],
  ] as const) {
    test(`a shape error at ${path}: ${name}`, async () => {
      expect(statusError(raw)?.path).toBe(path)
    })
  }

  test('a shape error at tokens says what was expected', async () => {
    expect(statusError(withTokens('500k'))?.expected).toMatch(/integer above 0.*null/)
  })
})

describe('journal: contextFiguresOf (HUD ADR 0012)', () => {
  /** `$.session.usage()`'s answer as the engine gives it, with a context of `context`. */
  const usageWith = (context: unknown): Record<string, unknown> => ({ startedAt: 1, context, rateLimits: [], cost: { totalUsd: 0.1 } })

  test('the usage answer and a session.measure event give the tokens and the window', async () => {
    const context = { tokens: 312345, window: 1000000, percent: 31 }
    expect(contextFiguresOf(usageWith(context))).toEqual({ tokens: 312345, window: 1000000 })
    expect(contextFiguresOf({ context, rateLimits: [], changed: ['context'] })).toEqual({ tokens: 312345, window: 1000000 })
  })

  test('no tokens yet (a fresh session, or one just compacted): the window with tokens null', async () => {
    expect(contextFiguresOf(usageWith({ window: 200000 }))).toEqual({ tokens: null, window: 200000 })
  })

  test('tokens 0, and a fraction, are kept', async () => {
    expect(contextFiguresOf(usageWith({ tokens: 0, window: 200000 }))).toEqual({ tokens: 0, window: 200000 })
    expect(contextFiguresOf(usageWith({ tokens: 12.5, window: 200000 }))).toEqual({ tokens: 12.5, window: 200000 })
  })

  test('a tokens value that is no finite number 0 or more reads as null; the window still counts', async () => {
    for (const tokens of [-1, '312k', null, Number.NaN, Number.POSITIVE_INFINITY, true, {}, []]) {
      expect(contextFiguresOf(usageWith({ tokens, window: 200000 }))).toEqual({ tokens: null, window: 200000 })
    }
  })

  test('a window that is no finite number above 0 gives no figures', async () => {
    for (const window of [0, -1, '1M', null, undefined, Number.NaN, Number.POSITIVE_INFINITY, true, {}]) {
      expect(contextFiguresOf(usageWith({ tokens: 312345, window }))).toBeNull()
    }
  })

  test('no context object, or no object at all, gives no figures', async () => {
    for (const raw of [null, undefined, 'usage', 3, [], {}, usageWith(null), usageWith([]), usageWith('context'), usageWith(undefined)]) {
      expect(contextFiguresOf(raw)).toBeNull()
    }
  })

  test('every other key, known or unknown, changes nothing', async () => {
    const context = { tokens: 312345, window: 1000000, percent: 'odd', breakdown: { rows: 'x' }, compactAt: 800000 }
    expect(contextFiguresOf({ ...usageWith(context), rateLimits: 'odd', newKey: { deep: [1] } })).toEqual({ tokens: 312345, window: 1000000 })
  })
})

describe('journal: the 0.18 marker', () => {
  /** The sign `decodeStatus` reads from a brief; null when it decoded or failed another way. */
  const signOf = (raw: unknown) => {
    const decoded = decodeStatus(raw)
    return decoded.ok || decoded.error.kind !== 'Outdated' ? null : decoded.error.sign
  }

  test('a brief with nested_matches carries the marker, whatever its value; one without it does not', async () => {
    expect(hasStatusMarker(ALL)).toBe(true)
    expect(hasStatusMarker({ ...ALL, nested_matches: null })).toBe(true)
    expect(hasStatusMarker({ ...ALL, nested_matches: 'x' })).toBe(true)
    expect(hasStatusMarker({ features: ALL.features, session_match: null, branch_match: null })).toBe(false)
    expect(hasStatusMarker({})).toBe(false)
  })

  test('JSON that is no object says nothing about the version: it carries no missing marker', async () => {
    for (const raw of [null, [], 'x', 3]) expect(hasStatusMarker(raw)).toBe(true)
  })

  test('R3: a brief with no nested_matches key is Outdated (MissingMarker), never a shape error', async () => {
    const { nested_matches: _gone, ...older } = ALL
    expect(signOf(older)).toEqual({ kind: 'MissingMarker' })
    expect(statusError(older)).toBeNull()
  })

  test('a brief as an older journal.py prints it is Outdated, though its features lack publish and lifecycle too', async () => {
    for (const raw of Object.values(STATUS_GOLDEN)) expect(signOf(olderStatus(raw))).toEqual({ kind: 'MissingMarker' })
  })

  test('nested_matches present but null is a BadShape at that key, not Outdated', async () => {
    expect(signOf({ ...ALL, nested_matches: null })).toBeNull()
    expect(statusError({ ...ALL, nested_matches: null })?.path).toBe('$.nested_matches')
  })

  test('JSON that is no object is a BadShape at $, not Outdated', async () => {
    for (const raw of [null, [], 'x', 3]) {
      expect(signOf(raw)).toBeNull()
      expect(statusError(raw)?.path).toBe('$')
    }
  })
})

describe('journal: decodePosition', () => {
  for (const [stream, raw] of Object.entries(POSITION_GOLDEN)) {
    test(`the golden ${stream} position decodes`, async () => {
      const doc = positionOf(raw)
      expect(doc.stream).toBe(raw.stream)
      expect(doc.version).toBe(raw.version)
      expect(doc.lifecycle).toBe(raw.lifecycle)
      expect(doc.phases).toEqual(raw.phases)
      expect(doc.decisions.map(decision => decision.seq)).toEqual(raw.decisions.map(decision => decision.seq))
      expect(doc.tasks === null).toBe(raw.tasks === null)
    })
  }

  test('the flow position: every field as journal.py printed it, camelCase', async () => {
    const doc = positionOf(FLOW)
    expect(doc.current).toEqual({ phase: 'implement', enteredAt: '2026-10-01T11:53:00+00:00', isImplied: false })
    expect(doc.publish).toEqual({ kind: 'authorized', by: 'gate-decision', seq: 42, at: '2026-10-01T11:55:00+00:00' })
    expect(doc.phases['route-and-map']).toBe('skipped')
    expect(doc.phases.review).toBe('revisited')
    expect(doc.artifacts).toEqual({
      worklog: { path: 'docs/prd/golden-flow.worklog.md', from: 'event' },
      prd: 'docs/prd/golden-flow.md',
      adrs: ['docs/adr/0002-golden-other.md', 'docs/adr/0001-golden-choice.md'],
    })
    // D9: the tasks exactly as the journal parsed them: a `*` bullet (T003), a line with no title (T004, R2)
    expect(doc.tasks).toEqual([
      { id: 'T001', title: 'the declarations', section: 'Declarations', isTicked: true, isDone: true, lastVerify: { outcome: 'pass', at: '2026-10-01T11:50:00+00:00' } },
      { id: 'T002', title: 'the bodies', section: 'Bodies', isTicked: false, isDone: false, lastVerify: { outcome: 'fail', at: '2026-10-01T11:54:00+00:00' } },
      { id: 'T003', title: 'a star bullet', section: 'Bodies', isTicked: true, isDone: false, lastVerify: null },
      { id: 'T004', title: null, section: 'Bodies', isTicked: false, isDone: false, lastVerify: null },
    ])
    // oldest first, as printed, each with its real seq
    expect(doc.decisions).toEqual([
      { seq: 29, gate: 'clarify', question: 'one widget or two?', decision: 'two', raisedBy: 'orchestrator', mode: 'executive', at: '2026-10-01T11:42:00+00:00' },
      { seq: 42, gate: 'publish', question: 'open the MR before the second review?', decision: 'publish', raisedBy: 'user', mode: 'ask', at: '2026-10-01T11:55:00+00:00' },
    ])
    expect(doc.lastVerify).toEqual({ outcome: 'fail', taskIds: ['T002'], at: '2026-10-01T11:54:00+00:00' })
    expect(doc.verdict).toEqual({
      seq: 39,
      at: '2026-10-01T11:52:00+00:00',
      verdict: 'not-ready',
      criteria: { 'SC-001': 'met', 'SC-002': 'unmet' },
      dispositions: { 'src/golden.py:12': 'fixed', 'src/other.py:?': 'deferred' },
      note: null,
      verdictCount: 1,
      // #129: the verdict's own round (2) is not the count of verdicts (1)
      reviewRound: { kind: 'Own', round: 2 },
    })
  })

  test('the signals position: the trace as journal.py picked it, both rankings decoded, one signals gap', async () => {
    const raw = POSITION_GOLDEN.signals
    const doc = positionOf(raw)
    expect(doc.trace.signalsGaps).toEqual([{ seq: raw.trace.signals_missing[0]?.seq, at: raw.trace.signals_missing[0]?.at }])
    expect(doc.trace.designRanking).toEqual({
      seq: raw.trace.design_ranking.seq,
      at: raw.trace.design_ranking.at,
      ranking: {
        kind: 'Ranked',
        source: 'regex',
        files: [
          { path: 'src/golden.py', fix: 'top', churn: 'high', fanIn: null },
          { path: 'src/other.py', fix: 'low', churn: 'low', fanIn: 'mid' },
        ],
      },
    })
    expect(doc.trace.reviewRanking).toEqual({
      seq: raw.trace.review_ranking.seq,
      at: raw.trace.review_ranking.at,
      ranking: { kind: 'Ranked', source: 'graph', files: [{ path: 'src/golden.py', fix: 'top', churn: 'high', fanIn: 'top' }] },
    })
    // the review ranking rides on the verdict position names
    expect(doc.trace.reviewRanking?.seq).toBe(doc.verdict?.seq)
    expect(doc.dispositions).toEqual({})
  })

  test('a stream that records no trace value: the empty trace', async () => {
    expect(positionOf(FLOW).trace).toEqual(EMPTY_TRACE)
    expect(positionOf(POSITION_GOLDEN.started).trace).toEqual(EMPTY_TRACE)
  })

  test('the dispositions position: the fold per key, the verdict\'s note and round', async () => {
    const raw = POSITION_GOLDEN.dispositions
    const doc = positionOf(raw)
    expect(doc.dispositions).toMatchObject({
      'src/golden.py:12': { state: 'fixed', seq: 7, at: '2026-10-01T11:20:00+00:00' },
      'src/golden.py:30': { state: 'deferred', seq: 3, at: '2026-10-01T11:16:00+00:00' },
      'src/other.py:?': { state: 'fixing', seq: 3, at: '2026-10-01T11:16:00+00:00' },
    })
    // each label as journal.py printed it: absent (a 0.21.0 journal.py) reads as null
    for (const [key, entry] of Object.entries(raw.dispositions)) {
      expect(doc.dispositions[key]?.label).toBe(labelOf(entry))
    }
    expect(Object.keys(doc.dispositions)).toHaveLength(3)
    expect(doc.verdict).toMatchObject({ verdict: 'ready', note: 'the round closes', verdictCount: 1, dispositions: { 'src/golden.py:12': 'fixed' } })
    // a verdict that recorded no round of its own: review_round null
    expect(doc.verdict?.reviewRound).toEqual({ kind: 'None' })
  })

  test('#129: the verdict\'s own round: absent (shipgate older than 0.52.0) is Unprinted, null is None, an integer is Own, 0 included', async () => {
    const own = (reviewRound: unknown): unknown => {
      const { review_round: _r, ...rest } = FLOW.verdict
      return positionOf({ ...FLOW, verdict: reviewRound === undefined ? rest : { ...rest, review_round: reviewRound } }).verdict?.reviewRound
    }
    expect(own(undefined)).toEqual({ kind: 'Unprinted' })
    expect(own(null)).toEqual({ kind: 'None' })
    expect(own(3)).toEqual({ kind: 'Own', round: 3 })
    expect(own(0)).toEqual({ kind: 'Own', round: 0 })
    // journal.py sets no upper bound: a round past 2^53 is a round, not a failure of the whole position
    expect(own(2 ** 60)).toEqual({ kind: 'Own', round: 2 ** 60 })
    // the count stays as journal.py printed it, whatever the own round
    expect(positionOf({ ...FLOW, verdict: { ...FLOW.verdict, review_round: 5 } }).verdict?.verdictCount).toBe(1)
  })

  test('a folded label: absent reads as null (shipgate 0.21.0 prints none), null is null, text is kept with its control characters out', async () => {
    const at = '2026-10-01T11:00:00+00:00'
    const entry = { state: 'fixing', seq: 9, at }
    const labelled = (label: unknown): unknown => positionOf({ ...FLOW, dispositions: { 'a.ts:1': label === undefined ? entry : { ...entry, label } } }).dispositions['a.ts:1']?.label
    expect(labelled(undefined)).toBeNull()
    expect(labelled(null)).toBeNull()
    expect(labelled('flush-older-sync')).toBe('flush-older-sync')
    expect(labelled('flush\u001b[31m-older\u0007')).toBe('flush[31m-older')
  })

  test('a ranking that breaks the contract is Unreadable inside a strict envelope, never a failure', async () => {
    const trace = { ...FLOW.trace, review_ranking: { seq: 4, at: '2026-10-01T11:00:00+00:00', ranking: { source: 'graph', files: { 'a.py': {} } } } }
    expect(positionOf({ ...FLOW, trace }).trace.reviewRanking).toEqual({ seq: 4, at: '2026-10-01T11:00:00+00:00', ranking: { kind: 'Unreadable' } })
  })

  test('the other streams: a worklog found by its name, no phase yet, no worklog', async () => {
    expect(positionOf(POSITION_GOLDEN.named).artifacts.worklog).toEqual({ path: 'docs/prd/golden-named.worklog.md', from: 'name' })
    expect(positionOf(POSITION_GOLDEN.named).tasks?.[0]?.section).toBeNull()
    expect(positionOf(POSITION_GOLDEN.started).current).toBeNull()
    expect(positionOf(POSITION_GOLDEN.started)).toMatchObject({ tasks: null, lastVerify: null, verdict: null, artifacts: { worklog: null, prd: null, adrs: [] } })
    expect(positionOf(POSITION_GOLDEN.done).lifecycle).toBe('terminal')
  })

  test('verdict map keys the HUD cannot draw are left out: a criteria key that is no SC id; dispositions keep any key', async () => {
    const verdict = { ...FLOW.verdict, criteria: { 'SC-001': 'met', 'acceptance': 'met' }, dispositions: { 'any text:1': 'rejected' } }
    expect(positionOf({ ...FLOW, verdict }).verdict).toMatchObject({ criteria: { 'SC-001': 'met' }, dispositions: { 'any text:1': 'rejected' } })
    // a verify-run's task id that is no task id cannot name a task: left out, the others kept
    const lastVerify = { ...FLOW.last_verify, task_ids: ['T002', 'all'] }
    expect(positionOf({ ...FLOW, last_verify: lastVerify }).lastVerify?.taskIds).toEqual(['T002'])
  })

  test('0.21 marker: a position with no trace key is Outdated (MissingTrace), never a BadShape', async () => {
    const { trace: _trace, ...older } = FLOW
    const decoded = decodePosition(older)
    expect(decoded.ok ? null : decoded.error).toEqual({ kind: 'Outdated', sign: { kind: 'MissingTrace' } })
    // looked for first: a 0.20 position also lacks dispositions and the verdict's round
    const { trace: _t, dispositions: _d, ...older020 } = POSITION_GOLDEN.dispositions
    const verdict020 = { ...older020.verdict, note: undefined, round: undefined }
    const decoded020 = decodePosition({ ...older020, verdict: verdict020 })
    expect(decoded020.ok ? null : decoded020.error).toEqual({ kind: 'Outdated', sign: { kind: 'MissingTrace' } })
    expect(hasPositionMarker(older)).toBe(false)
    // a present key with a wrong value is no sign of an older journal.py: a BadShape
    expect(hasPositionMarker({ ...FLOW, trace: null })).toBe(true)
    expect(positionError({ ...FLOW, trace: null })?.path).toBe('$.trace')
    // not an object: no answer about the version, so a BadShape at `$`
    expect(hasPositionMarker('flow')).toBe(true)
  })

  const artifacts = FLOW.artifacts
  const task = FLOW.tasks[0]
  const decision = FLOW.decisions[0]
  const ranked = { seq: 4, at: '2026-10-01T11:00:00+00:00', ranking: { source: 'graph', files: [] } }
  const folded = { state: 'fixing', seq: 9, at: '2026-10-01T11:00:00+00:00' }
  for (const [name, raw, path] of [
    ['not an object', 'flow', '$'],
    ['last_verify renamed', { ...FLOW, last_verify: undefined, lastVerify: FLOW.last_verify }, '$.last_verify'],
    ['version of another type', { ...FLOW, version: '17' }, '$.version'],
    ['a phase missing', { ...FLOW, phases: { ...FLOW.phases, review: undefined } }, '$.phases.review'],
    ['a mark outside the vocabulary', { ...FLOW, phases: { ...FLOW.phases, design: 'passed' } }, '$.phases.design'],
    ['tasks neither null nor a list', { ...FLOW, tasks: {} }, '$.tasks'],
    ['a task id outside the grammar', { ...FLOW, tasks: [{ ...task, id: 'T001a' }] }, '$.tasks[0].id'],
    ['an empty title (R2: null, never empty)', { ...FLOW, tasks: [{ ...task, title: '' }] }, '$.tasks[0].title'],
    ['a task flag renamed', { ...FLOW, tasks: [{ ...task, done: undefined, is_done: true }] }, '$.tasks[0].done'],
    ['a task verify outcome outside the vocabulary', { ...FLOW, tasks: [{ ...task, last_verify: { outcome: 'flaky', at: '2026-10-01T11:50:00+00:00' } }] }, '$.tasks[0].last_verify.outcome'],
    ['decisions missing', { ...FLOW, decisions: undefined }, '$.decisions'],
    ['a decision without a seq', { ...FLOW, decisions: [{ ...decision, seq: undefined }] }, '$.decisions[0].seq'],
    ['a decision raised by someone else', { ...FLOW, decisions: [{ ...decision, raised_by: 'bot' }] }, '$.decisions[0].raised_by'],
    ['a decision mode outside the vocabulary', { ...FLOW, decisions: [{ ...decision, mode: 'auto' }] }, '$.decisions[0].mode'],
    ['a decision text of another type (journal.py prints null)', { ...FLOW, decisions: [{ ...decision, decision: ['publish'] }] }, '$.decisions[0].decision'],
    ['a verdict outside the vocabulary', { ...FLOW, verdict: { ...FLOW.verdict, verdict: 'ok' } }, '$.verdict.verdict'],
    ['a disposition outside the vocabulary', { ...FLOW, verdict: { ...FLOW.verdict, dispositions: { 'a.ts:1': 'ignored' } } }, '$.verdict.dispositions["a.ts:1"]'],
    // `fixing` is a folded state only: a verdict's own map keeps its three closed states
    ['fixing in the verdict\'s own map', { ...FLOW, verdict: { ...FLOW.verdict, dispositions: { 'a.ts:1': 'fixing' } } }, '$.verdict.dispositions["a.ts:1"]'],
    ['a verdict with no note key (absent is not null)', { ...FLOW, verdict: { ...FLOW.verdict, note: undefined } }, '$.verdict.note'],
    ['a verdict note of another type', { ...FLOW, verdict: { ...FLOW.verdict, note: 3 } }, '$.verdict.note'],
    ['a verdict with no round', { ...FLOW, verdict: { ...FLOW.verdict, round: undefined } }, '$.verdict.round'],
    ['a non-integer round', { ...FLOW, verdict: { ...FLOW.verdict, round: 1.5 } }, '$.verdict.round'],
    ['a round of zero (a verdict counts itself)', { ...FLOW, verdict: { ...FLOW.verdict, round: 0 } }, '$.verdict.round'],
    ['a round as text', { ...FLOW, verdict: { ...FLOW.verdict, round: '2' } }, '$.verdict.round'],
    ['a round as a boolean', { ...FLOW, verdict: { ...FLOW.verdict, round: true } }, '$.verdict.round'],
    ['a negative own round', { ...FLOW, verdict: { ...FLOW.verdict, review_round: -1 } }, '$.verdict.review_round'],
    ['a non-integer own round', { ...FLOW, verdict: { ...FLOW.verdict, review_round: 1.5 } }, '$.verdict.review_round'],
    ['an own round as text', { ...FLOW, verdict: { ...FLOW.verdict, review_round: '2' } }, '$.verdict.review_round'],
    ['an own round as a boolean', { ...FLOW, verdict: { ...FLOW.verdict, review_round: true } }, '$.verdict.review_round'],
    ['an own round as an object', { ...FLOW, verdict: { ...FLOW.verdict, review_round: { round: 1 } } }, '$.verdict.review_round'],
    ['dispositions missing', { ...FLOW, dispositions: undefined }, '$.dispositions'],
    ['dispositions as a list', { ...FLOW, dispositions: [] }, '$.dispositions'],
    ['a folded state outside the four', { ...FLOW, dispositions: { 'a.ts:1': { ...folded, state: 'done' } } }, '$.dispositions["a.ts:1"].state'],
    ['a folded disposition with no seq', { ...FLOW, dispositions: { 'a.ts:1': { ...folded, seq: undefined } } }, '$.dispositions["a.ts:1"].seq'],
    ['a folded disposition with a bad time', { ...FLOW, dispositions: { 'a.ts:1': { ...folded, at: 'yesterday' } } }, '$.dispositions["a.ts:1"].at'],
    ['a folded disposition as bare text', { ...FLOW, dispositions: { 'a.ts:1': 'fixing' } }, '$.dispositions["a.ts:1"]'],
    ['a folded label as a number', { ...FLOW, dispositions: { 'a.ts:1': { ...folded, label: 7 } } }, '$.dispositions["a.ts:1"].label'],
    ['a folded label as a list', { ...FLOW, dispositions: { 'a.ts:1': { ...folded, label: ['x'] } } }, '$.dispositions["a.ts:1"].label'],
    ['trace not an object', { ...FLOW, trace: [] }, '$.trace'],
    ['a trace with no review_ranking key', { ...FLOW, trace: { ...FLOW.trace, review_ranking: undefined } }, '$.trace.review_ranking'],
    ['a trace with no design_ranking key', { ...FLOW, trace: { ...FLOW.trace, design_ranking: undefined } }, '$.trace.design_ranking'],
    ['a trace with no signals_missing list', { ...FLOW, trace: { ...FLOW.trace, signals_missing: null } }, '$.trace.signals_missing'],
    ['a recorded ranking with no seq', { ...FLOW, trace: { ...FLOW.trace, review_ranking: { ...ranked, seq: undefined } } }, '$.trace.review_ranking.seq'],
    ['a recorded ranking with a bad time', { ...FLOW, trace: { ...FLOW.trace, design_ranking: { ...ranked, at: 'later' } } }, '$.trace.design_ranking.at'],
    ['a recorded ranking with no ranking key', { ...FLOW, trace: { ...FLOW.trace, review_ranking: { ...ranked, ranking: undefined } } }, '$.trace.review_ranking.ranking'],
    ['a signals gap with no seq', { ...FLOW, trace: { ...FLOW.trace, signals_missing: [{ at: '2026-10-01T11:00:00+00:00' }] } }, '$.trace.signals_missing[0].seq'],
    ['a signals gap with no time', { ...FLOW, trace: { ...FLOW.trace, signals_missing: [{ seq: 3 }] } }, '$.trace.signals_missing[0].at'],
    ['artifacts missing', { ...FLOW, artifacts: undefined }, '$.artifacts'],
    ['worklog_from missing beside a worklog', { ...FLOW, artifacts: { ...artifacts, worklog_from: null } }, '$.artifacts.worklog_from'],
    ['worklog_from beside no worklog', { ...FLOW, artifacts: { ...artifacts, worklog: null } }, '$.artifacts.worklog_from'],
    // R5: journal.py drops unsafe refs; one that gets through is a shape error, never read
    ['an absolute worklog', { ...FLOW, artifacts: { ...artifacts, worklog: '/etc/golden.worklog.md' } }, '$.artifacts.worklog'],
    ['a parent-traversal ADR', { ...FLOW, artifacts: { ...artifacts, adrs: ['docs/adr/0001-golden-choice.md', '../outside/adr/0003-x.md'] } }, '$.artifacts.adrs[1]'],
    ['a PRD behind a drive', { ...FLOW, artifacts: { ...artifacts, prd: 'C:/docs/prd/golden.md' } }, '$.artifacts.prd'],
    ['a PRD behind a scheme', { ...FLOW, artifacts: { ...artifacts, prd: 'file://docs/prd/golden.md' } }, '$.artifacts.prd'],
  ] as const) {
    test(`a shape error at ${path}: ${name}`, async () => {
      expect(positionError(raw)?.path).toBe(path)
    })
  }
})

describe('journal: decodeSidecarHomes', () => {
  test('the sidecar homes overlay the defaults key by key', async () => {
    const homes = decodeSidecarHomes(SIDECAR)
    expect(homes).toEqual({ ok: true, value: { globs: ['*/docs/prd/*.md', '*/docs/adr/*.md', '*/docs/prd/*.worklog.md'] } })
  })

  test('a sidecar with no artifact_homes object keeps the defaults, as journal.py does', async () => {
    expect(decodeSidecarHomes({ version: 1 })).toEqual({ ok: true, value: DEFAULT_HOMES })
    expect(decodeSidecarHomes({ version: 1, artifact_homes: 'docs/*.md' })).toEqual({ ok: true, value: DEFAULT_HOMES })
    expect(DEFAULT_HOMES.globs).toEqual(['docs/prd/*.md', 'docs/adr/*.md', 'docs/prd/*.worklog.md'])
  })

  test('a non-string home is skipped (the default stays); a home of another key joins', async () => {
    expect(decodeSidecarHomes({ artifact_homes: { adr: 7, notes: 'notes/*.md' } })).toEqual({
      ok: true,
      value: { globs: ['docs/prd/*.md', 'docs/adr/*.md', 'docs/prd/*.worklog.md', 'notes/*.md'] },
    })
  })

  test('a sidecar that is not an object is a shape error', async () => {
    for (const raw of [null, [], 'x', 3]) {
      const homes = decodeSidecarHomes(raw)
      expect(homes.ok ? null : homes.error.path).toBe('$')
    }
  })
})

describe('journal: sidecarVersionOf', () => {
  test('a version higher than the one this HUD knows is that version', async () => {
    expect(KNOWN_SIDECAR_VERSION).toBe(2)
    expect(sidecarVersionOf({ ...SIDECAR, version: 3 })).toBe(3)
    expect(sidecarVersionOf({ version: 17 })).toBe(17)
  })

  test('the known version, a lower one, an absent one and a version that is no safe integer are null', async () => {
    for (const raw of [
      SIDECAR,
      { version: 2 },
      { version: 1 },
      { version: 0 },
      { version: -3 },
      {},
      { version: '3' },
      { version: 2.5 },
      { version: 2 ** 60 },
      { version: null },
      null,
      [],
      'x',
    ]) {
      expect(sidecarVersionOf(raw)).toBeNull()
    }
  })
})

describe('journal: declaresNoJournal (shipgate ADR 0028, J2)', () => {
  test('an object whose own db is JSON null declares no journal, whatever else it holds', async () => {
    for (const raw of [{ db: null }, { version: 2, db: null }, { ...SIDECAR, version: 2, db: null }, { version: 3, db: null }]) {
      expect([raw, declaresNoJournal(raw)]).toEqual([raw, true])
    }
  })

  test('a missing db key, or a db of any other type, keeps the journal', async () => {
    for (const raw of [
      SIDECAR,
      {},
      { version: 2 },
      { db: '.claude/shipgate.db' },
      { db: '' },
      { db: 'null' },
      { db: 0 },
      { db: false },
      { db: [] },
      { db: [null] },
      { db: {} },
      { db: undefined },
      { settings: { db: null } },
    ]) {
      expect([raw, declaresNoJournal(raw)]).toEqual([raw, false])
    }
  })

  test('a value that is not a plain object never declares anything', async () => {
    for (const raw of [null, undefined, [], [{ db: null }], 'db', '{"db": null}', 0, false]) {
      expect([raw, declaresNoJournal(raw)]).toEqual([raw, false])
    }
  })

  test('only an own db key counts: an inherited one, and a JSON "__proto__" key, do not', async () => {
    expect(declaresNoJournal(Object.create({ db: null }))).toBe(false)
    // JSON.parse makes "__proto__" an own data key; it sets no prototype, so no db is inherited either
    const parsed = parseJson('{"__proto__": {"db": null}}')
    expect(parsed.ok).toBe(true)
    expect(declaresNoJournal(parsed.ok ? parsed.value : null)).toBe(false)
  })
})

// The pin to shipgate's hooks: fixtures.sidecar.ts is generated by shipgate's contract test from
// what `hooks/_common.load_project` makes of each settings text. Where Python read the text as an
// object, the HUD's rule must give the hooks' verdict; where it did not, the HUD keeps today's view
// (a project, so journal.py's failure shows and the publish gate holds), so the rule says no.
describe('journal: declaresNoJournal agrees with shipgate\'s hooks on every settings text', () => {
  test('the table holds both verdicts and an unparsed text, so the agreement is not vacuous', async () => {
    expect(SIDECAR_CASES.some(row => row.parsed && row.hooks === 'none')).toBe(true)
    expect(SIDECAR_CASES.some(row => row.parsed && row.hooks === 'project')).toBe(true)
    expect(SIDECAR_CASES.some(row => !row.parsed)).toBe(true)
  })

  for (const row of SIDECAR_CASES) {
    test(`${row.name}: ${row.parsed ? `the hooks say ${row.hooks}` : 'not parsed: the HUD keeps the project'}`, async () => {
      const parsed = parseJson(row.text)
      const raw = parsed.ok ? parsed.value : null
      expect(declaresNoJournal(raw)).toBe(row.parsed ? row.hooks === 'none' : false)
    })
  }
})

describe('journal: failureText', () => {
  const failures: readonly (readonly [ReadFailure, RegExp])[] = [
    [{ kind: 'Cut' }, /cut/],
    [{ kind: 'CannotStart', message: 'spawn python3 ENOENT' }, /did not start: spawn python3 ENOENT/],
    [{ kind: 'Exited', exitCode: 1, stderr: "Traceback (most recent call last):\n  File x\nInfraError: stream 'feature/x' has no events\n\n" }, /exited 1: InfraError: stream 'feature\/x' has no events$/],
    [{ kind: 'Exited', exitCode: 3, stderr: '' }, /exited 3$/],
    [{ kind: 'Truncated' }, /more output than/],
    [{ kind: 'NotJson', message: 'Unexpected token < in JSON' }, /no JSON: Unexpected token < in JSON/],
    [{ kind: 'BadShape', error: { path: '$.features[0].lifecycle', expected: 'live, dormant or terminal' } }, /\$\.features\[0\]\.lifecycle.*live, dormant or terminal/],
  ]

  for (const [failure, text] of failures) {
    test(`${failure.kind}: one line naming the cause`, async () => {
      const line = failureText(failure)
      expect(line).toMatch(text)
      expect(line).not.toMatch(/[\n\r\u0000-\u001f]/)
    })
  }

  test('a BadShape is a contract mismatch, not a known old version: the path and what was expected, no version', async () => {
    const line = failureText({ kind: 'BadShape', error: { path: '$.features[0].publish', expected: 'an object' } })
    expect(line).toBe('journal.py printed a shape this HUD does not read at $.features[0].publish (expected an object)')
    expect(line).not.toContain(MIN_SHIPGATE_VERSION)
  })

  test('a long stderr line is cut, never a wall of text', async () => {
    expect(failureText({ kind: 'Exited', exitCode: 1, stderr: 'x'.repeat(5000) }).length).toBeLessThanOrEqual(240)
  })
})

describe('journal: outdatedText', () => {
  test('an argument argparse refused is named', async () => {
    expect(outdatedText({ kind: 'UnknownArgument', argument: 'position' })).toBe('journal.py does not know position')
  })

  test('a missing marker names the key status --json did not print', async () => {
    expect(outdatedText({ kind: 'MissingMarker' })).toBe('journal.py status --json printed no nested_matches key')
  })

  test('a missing trace names the key position --json did not print', async () => {
    expect(outdatedText({ kind: 'MissingTrace' })).toBe('journal.py position --json printed no trace key')
  })

  test('the read floor is 0.21.0: the first journal.py whose position prints the trace', async () => {
    expect(MIN_SHIPGATE_VERSION).toBe('0.21.0')
  })

  test('a refused argument is one line, cut, never a wall of text', async () => {
    const line = outdatedText({ kind: 'UnknownArgument', argument: `x\n\u0007${'y'.repeat(5000)}` })
    expect(line).not.toMatch(/[\n\r\u0000-\u001f]/)
    expect(line.length).toBeLessThanOrEqual(240)
  })
})

describe('journal: rankingOf (HUD ADR 0007)', () => {
  test('rankingOf decodes to journal.py\'s contract: source required, unavailable a reason, files and labels optional', async () => {
    expect(rankingOf({ source: 'none', unavailable: 'shallow' })).toEqual({ kind: 'Unavailable', reason: 'shallow' })
    expect(rankingOf({ source: 'none', files: [] })).toEqual({ kind: 'Ranked', source: 'none', files: [] })
    // journal.py accepts these: `files` and each label are optional, and checked only when present
    expect(rankingOf({ source: 'graph' })).toEqual({ kind: 'Ranked', source: 'graph', files: [] })
    expect(rankingOf({ source: 'graph', files: [{ path: 'a.py', fix: 'top' }] })).toEqual({ kind: 'Ranked', source: 'graph', files: [{ path: 'a.py', fix: 'top', churn: null, fanIn: null }] })
    for (const [label, value] of [
      ['an object keyed by path (a row from before 0.20.0)', { source: 'graph', files: { 'a.py': { fix: 'top' } } }],
      ['an unknown source', { source: 'codegraph', files: [] }],
      ['no source', { files: [] }],
      ['unavailable with no source', { unavailable: 'shallow' }],
      ['a label outside the four', { source: 'graph', files: [{ path: 'a.py', fix: 'hot', churn: null, fan_in: null }] }],
      ['a file with no path', { source: 'graph', files: [{ fix: 'top', churn: null, fan_in: null }] }],
      ['an unavailable reason that is no text', { source: 'none', unavailable: ['shallow'] }],
      ['not an object', 'graph'],
      ['null', null],
    ] as const) {
      expect([label, rankingOf(value)]).toEqual([label, { kind: 'Unreadable' }])
    }
  })
})

describe('journal: usageWindowsOf (HUD ADR 0013)', () => {
  /** `$.session.usage()`'s answer as the engine gives it, with the windows `rateLimits`. */
  const usageWith = (rateLimits: unknown): Record<string, unknown> => ({ startedAt: 1, context: { tokens: 1, window: 2 }, rateLimits, cost: { totalUsd: 0.1 } })
  const RESET = '2026-12-12T01:10:00+01:00'
  const RESET_MS = Date.parse(RESET)

  test('each kind the engine names, from the usage answer and from a session.measure event', async () => {
    const windows = [
      { kind: 'five_hour', percentUsed: 62, resetsAt: RESET },
      { kind: 'seven_day', percentUsed: 15.5, resetsAt: RESET },
      { kind: 'spend_limit', percentUsed: 104.2 },
    ]
    const decoded = {
      FiveHour: { percent: 62, resetsAt: RESET_MS },
      SevenDay: { percent: 15.5, resetsAt: RESET_MS },
      SpendLimit: { percent: 104.2, resetsAt: null },
    }
    expect(usageWindowsOf(usageWith(windows))).toEqual(decoded)
    expect(usageWindowsOf({ context: { window: 2 }, rateLimits: windows, changed: ['rateLimits'] })).toEqual(decoded)
  })

  test('each window is stored under its kind, whatever the engine\'s order', async () => {
    const windows = [
      { kind: 'spend_limit', percentUsed: 1 },
      { kind: 'seven_day', percentUsed: 2 },
      { kind: 'five_hour', percentUsed: 3 },
    ]
    expect(usageWindowsOf(usageWith(windows))).toEqual({ FiveHour: { percent: 3, resetsAt: null }, SevenDay: { percent: 2, resetsAt: null }, SpendLimit: { percent: 1, resetsAt: null } })
  })

  test('a missing or unparsable resetsAt gives resetsAt null; the window stays', async () => {
    for (const resetsAt of [undefined, null, '', 'soon', 1765500000000, true, {}]) {
      expect(usageWindowsOf(usageWith([{ kind: 'five_hour', percentUsed: 62, resetsAt }]))).toEqual({ FiveHour: { percent: 62, resetsAt: null } })
    }
  })

  test('a kind the HUD cannot name is left out', async () => {
    const windows = [{ kind: 'seven_day_opus', percentUsed: 40 }, { kind: 'FIVE_HOUR', percentUsed: 1 }, { percentUsed: 2 }, { kind: 7, percentUsed: 3 }, { kind: 'five_hour', percentUsed: 62 }]
    expect(usageWindowsOf(usageWith(windows))).toEqual({ FiveHour: { percent: 62, resetsAt: null } })
  })

  test('a share that is no finite number 0 or more leaves its window out', async () => {
    for (const percentUsed of [-1, '62%', '62', null, undefined, Number.NaN, Number.POSITIVE_INFINITY, true, {}]) {
      expect(usageWindowsOf(usageWith([{ kind: 'five_hour', percentUsed }]))).toEqual({})
    }
    expect(usageWindowsOf(usageWith([{ kind: 'five_hour', percentUsed: 0 }]))).toEqual({ FiveHour: { percent: 0, resetsAt: null } })
  })

  test('an entry that is no object is left out; the others stay', async () => {
    const windows = [null, 'five_hour', 62, [], { kind: 'seven_day', percentUsed: 15 }]
    expect(usageWindowsOf(usageWith(windows))).toEqual({ SevenDay: { percent: 15, resetsAt: null } })
  })

  test('of two windows of one kind, the first that reads is kept', async () => {
    const windows = [{ kind: 'five_hour', percentUsed: 62 }, { kind: 'five_hour', percentUsed: 99 }]
    expect(usageWindowsOf(usageWith(windows))).toEqual({ FiveHour: { percent: 62, resetsAt: null } })
    const badFirst = [{ kind: 'five_hour', percentUsed: 'x' }, { kind: 'five_hour', percentUsed: 62 }]
    expect(usageWindowsOf(usageWith(badFirst))).toEqual({ FiveHour: { percent: 62, resetsAt: null } })
  })

  test('an empty list, an absent or non-list rateLimits, or no object at all: no window', async () => {
    for (const raw of [usageWith([]), usageWith(undefined), usageWith(null), usageWith('five_hour'), usageWith({ kind: 'five_hour', percentUsed: 1 }), null, undefined, 'usage', 3, [], {}]) {
      expect(usageWindowsOf(raw)).toEqual({})
    }
  })

  test('unknown keys in an entry or the answer change nothing', async () => {
    const windows = [{ kind: 'five_hour', percentUsed: 62, resetsAt: RESET, isLimited: true, overage: { x: 1 } }]
    expect(usageWindowsOf({ ...usageWith(windows), newKey: [1] })).toEqual({ FiveHour: { percent: 62, resetsAt: RESET_MS } })
  })
})

describe('journal: a stream\'s kind (#158, HUD ADR 0005 amendment A1)', () => {
  /** A raw entry with `key` left out, as a journal.py older than 0.58.0 prints it. */
  const without = (raw: Record<string, unknown>, key: string): Record<string, unknown> => Object.fromEntries(Object.entries(raw).filter(([name]) => name !== key))

  test('"lead" decodes as a lead stream, in a status entry and at the top of a position', async () => {
    expect(statusOf(withFirstFeature({ ...FIRST, kind: 'lead' })).features[0]?.kind).toBe('lead')
    expect(positionOf({ ...FLOW, kind: 'lead' }).kind).toBe('lead')
  })

  test('"work" and an absent key (a shipgate older than 0.58.0) decode as a work stream', async () => {
    expect(statusOf(withFirstFeature({ ...FIRST, kind: 'work' })).features[0]?.kind).toBe('work')
    expect(statusOf(withFirstFeature(without(FIRST, 'kind'))).features[0]?.kind).toBe('work')
    expect(positionOf({ ...FLOW, kind: 'work' }).kind).toBe('work')
    expect(positionOf(without(FLOW, 'kind')).kind).toBe('work')
  })

  // FR-008: any other value is a read that failed, at its own path; null is no absent key
  for (const value of ['Lead', '', null, 1, []] as const) {
    test(`${JSON.stringify(value)} is a shape error at the key's own path, never a stream kind`, async () => {
      expect(statusError(withFirstFeature({ ...FIRST, kind: value }))).toEqual({ path: '$.features[0].kind', expected: "'work' or 'lead'" })
      expect(positionError({ ...FLOW, kind: value })).toEqual({ path: '$.kind', expected: "'work' or 'lead'" })
    })
  }

  test('every golden entry decodes to the kind it prints: the lead scenario\'s two entries as lead, every other entry as work', async () => {
    const statuses = [...Object.values(STATUS_GOLDEN), STATUS_GOLDEN_WITHOUT_HANDOFF]
    const printedStatus = statuses.flatMap(raw => raw.features.map(feature => `${feature.stream}:${feature.kind}`))
    const decodedStatus = statuses.flatMap(raw => statusOf(raw).features.map(feature => `${feature.stream}:${feature.kind}`))
    expect(decodedStatus).toEqual(printedStatus)
    const positions = Object.values(POSITION_GOLDEN)
    expect(positions.map(raw => `${raw.stream}:${positionOf(raw).kind}`)).toEqual(positions.map(raw => `${raw.stream}:${raw.kind}`))
    // the fixture's one lead stream, once in a status brief and once as a position (shipgate 0.58.0, #138)
    expect([...decodedStatus, ...positions.map(raw => `${raw.stream}:${positionOf(raw).kind}`)].filter(entry => entry.endsWith(':lead'))).toEqual([
      'chore/golden-lead:lead',
      'chore/golden-lead:lead',
    ])
  })
})

describe('journal: the reason of a held publish (#58, HUD ADR 0005 amendment B1)', () => {
  const EXPECTED = "'security-review', 'builtin-finding' or 'not-ready'"

  test('an absent reason (a shipgate older than 0.61.0) decodes as the hold of 0.14.2, with no reason key', async () => {
    const status = statusOf(withFirstFeature({ ...FIRST, publish: { kind: 'held' } })).features[0]?.publish
    const position = positionOf({ ...FLOW, publish: { kind: 'held' } }).publish
    for (const publish of [status, position]) {
      expect(publish).toEqual({ kind: 'held' })
      expect(Object.keys(publish ?? {})).toEqual(['kind'])
    }
  })

  for (const reason of ['security-review', 'builtin-finding', 'not-ready'] as const) {
    test(`"${reason}" decodes as the key, in a status entry and at the top of a position`, async () => {
      expect(statusOf(withFirstFeature({ ...FIRST, publish: { kind: 'held', reason } })).features[0]?.publish).toEqual({ kind: 'held', reason })
      expect(positionOf({ ...FLOW, publish: { kind: 'held', reason } }).publish).toEqual({ kind: 'held', reason })
    })
  }

  // FR-014: any other value is a read that failed, at its own path; null is no absent key
  for (const value of ['Security-Review', '', null, 1] as const) {
    test(`${JSON.stringify(value)} is a shape error at the reason's own path, never a hold reason`, async () => {
      expect(statusError(withFirstFeature({ ...FIRST, publish: { kind: 'held', reason: value } }))).toEqual({ path: '$.features[0].publish.reason', expected: EXPECTED })
      expect(positionError({ ...FLOW, publish: { kind: 'held', reason: value } })).toEqual({ path: '$.publish.reason', expected: EXPECTED })
    })
  }
})

describe('journal: the golden entries\' hold reasons (#58, T016)', () => {
  /** A raw golden `publish` as journal.py printed it: its kind and its reason, the reason absent when it printed none. */
  const printedPublish = (raw: unknown): string => {
    const publish = recordOf(raw) ?? {}
    return Object.hasOwn(publish, 'reason') ? `${String(publish['kind'])}:${String(publish['reason'])}` : String(publish['kind'])
  }
  const decodedPublish = (publish: { readonly kind: string; readonly reason?: string }): string => (publish.reason === undefined ? publish.kind : `${publish.kind}:${publish.reason}`)
  const statuses = [...Object.values(STATUS_GOLDEN), STATUS_GOLDEN_WITHOUT_HANDOFF]
  const positions = Object.values(POSITION_GOLDEN)

  test('every golden entry that prints a reason decodes to that reason, in status features and in positions; the fixture holds one stream per reason in each', async () => {
    const printed = [
      ...statuses.flatMap(raw => raw.features.map(feature => `status ${feature.stream} ${printedPublish(feature.publish)}`)),
      ...positions.map(raw => `position ${raw.stream} ${printedPublish(raw.publish)}`),
    ]
    const decoded = [
      ...statuses.flatMap(raw => statusOf(raw).features.map(feature => `status ${feature.stream} ${decodedPublish(feature.publish)}`)),
      ...positions.map(raw => `position ${raw.stream} ${decodedPublish(positionOf(raw).publish)}`),
    ]
    expect(decoded).toEqual(printed)
    const reasons = decoded.filter(entry => /:(security-review|builtin-finding|not-ready)$/.test(entry)).map(entry => entry.replace(/^(status|position) \S+ held:/, '$1 '))
    expect([...new Set(reasons)].sort()).toEqual(['position builtin-finding', 'position not-ready', 'position security-review', 'status builtin-finding', 'status not-ready', 'status security-review'])
  })

  test('every golden entry with a held publish and no reason decodes to exactly { kind: \'held\' }', async () => {
    const heldWithout = [
      ...statuses.flatMap(raw => {
        const brief = statusOf(raw)
        return raw.features.flatMap((feature, index) => (printedPublish(feature.publish) === 'held' ? [brief.features[index]?.publish] : []))
      }),
      ...positions.flatMap(raw => (printedPublish(raw.publish) === 'held' ? [positionOf(raw).publish] : [])),
    ]
    expect(heldWithout.length).toBeGreaterThan(0)
    expect(heldWithout.filter(publish => JSON.stringify(publish) !== JSON.stringify({ kind: 'held' }))).toEqual([])
  })
})
