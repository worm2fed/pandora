// The publish gate's pure core: what a shell line publishes, and the verdict on it once the
// target branch's stream and the session's own are known. register.tsx resolves those (they
// need `$`) and builds one GateInputs value; `gateVerdict` decides. No `$` here, so the tests
// run it without an engine.

import type { BranchName, PublishAuthorization, PublishHoldReason, ReadFailure, StreamName } from '../types'
import { failureText } from './journal'
import { absurd } from './json'

/** A publish command's head as the hold names it. */
export type PublishHead = 'git push' | 'gh pr create' | 'glab mr create'

/**
 * Where a publish command runs. `Shell`: the shell's directory. `Path`: a literal path from
 * `git -C` or a leading `cd`, relative ones composed in order (register.tsx resolves it
 * against the shell's directory). `Unreadable`: a directory the scan cannot read (`cd -`,
 * `cd $X`, `-C "$(…)"`, a `cd` that may not have run); `why` names it.
 */
export type CommandDir =
  | { readonly kind: 'Shell' }
  | { readonly kind: 'Path'; readonly path: string }
  | { readonly kind: 'Unreadable'; readonly why: string }

/**
 * What a publish command publishes. `Head`: the HEAD of `dir`. `Branch`: one named branch,
 * normalized from a refspec (`+src:dst` gives `src`, `refs/heads/x` gives `x`), from
 * `gh pr create --head` (`owner:branch` gives `branch`) or `glab mr create --source-branch`.
 * `Unresolved`: no one branch (several refspecs, `--all`, `--branches`, `--mirror`, `--tags`,
 * a deletion, an argument the scan cannot read); `why` names it.
 */
export type PublishedRef =
  | { readonly kind: 'Head' }
  | { readonly kind: 'Branch'; readonly name: string }
  | { readonly kind: 'Unresolved'; readonly why: string }

/** One publish command as the scan reads it: its head, where it runs, what it publishes (HUD ADR 0005). */
export interface PublishCommand {
  readonly head: PublishHead
  readonly dir: CommandDir
  readonly ref: PublishedRef
}

/** A line's publish commands: at least one, in textual order (`CommandScan`). */
export type PublishCommands = readonly [PublishCommand, ...PublishCommand[]]

/**
 * What a shell line does, as far as the gate can tell: it `publishes` (every publish command
 * in it, in textual order; a literal string fed to a shell adds its own where it stands), it is
 * `clear` (publishes nothing), or it is `opaque` (it runs text the scan cannot read,
 * `… | bash` or `sh -c "$X"`; `why` names it). Textual order is the order the scan reads, not
 * the order the shell runs: a heredoc body's publishes are listed where the body is read, after
 * the rest of its owner line (`bash <<EOF && git push origin b` lists `b` before the body's). A
 * publish anywhere in the line wins over an opaque part. An opaque line is a documented limit
 * and passes (HUD ADR 0005).
 */
export type CommandScan =
  | { readonly kind: 'publishes'; readonly commands: PublishCommands }
  | { readonly kind: 'clear' }
  | { readonly kind: 'opaque'; readonly why: string }

/**
 * The stream of the branch a publish command publishes. `Stream`: the branch has one, with its
 * publish authorization. `LeadStream`: the branch names a lead stream, which takes no go, so
 * the variant carries no publish authorization (HUD ADR 0005, amendment A2). `NoStream`: the
 * branch was resolved, and no stream carries it.
 * `Unresolved`: no one branch could be named (several refspecs, `--all`, `--mirror`, a
 * deletion, a detached HEAD); `why` says which. `Unknown`: reading it failed. A read that
 * shows an outdated journal.py is no target: the whole line's inputs are `Outdated`.
 */
export type TargetBinding =
  | { readonly kind: 'Stream'; readonly branch: BranchName; readonly stream: StreamName; readonly publish: PublishAuthorization }
  | { readonly kind: 'LeadStream'; readonly branch: BranchName; readonly stream: StreamName }
  | { readonly kind: 'NoStream'; readonly branch: BranchName }
  | { readonly kind: 'Unresolved'; readonly why: string }
  | { readonly kind: 'Unknown'; readonly failure: ReadFailure }

/**
 * The session's own stream at the gate, read fresh: the fallback for a target with no stream.
 * `Stream`: the session is bound. `LeadStream`: the session is bound to a lead stream, which
 * takes no go, so the variant carries no publish authorization (HUD ADR 0005, amendment A2).
 * `None`: it drives no stream. `Unknown`: reading it failed. A
 * refresh that shows an outdated journal.py is no bound stream: the inputs are `Outdated`.
 */
export type BoundStream =
  | { readonly kind: 'Stream'; readonly stream: StreamName; readonly publish: PublishAuthorization }
  | { readonly kind: 'LeadStream'; readonly stream: StreamName }
  | { readonly kind: 'None' }
  | { readonly kind: 'Unknown'; readonly failure: ReadFailure }

/** One publish command of a line, and the stream of the branch it publishes. */
export interface PublishTarget {
  readonly command: PublishCommand
  readonly target: TargetBinding
}

/**
 * Everything the gate decides on, built once per checked line. The first five pass with
 * nothing to check: the line publishes nothing (or is opaque), the session draws no surface,
 * the project has no sidecar, journal.py was not found, or journal.py is older than the
 * shipgate this HUD needs (`Outdated`: the gate's refresh or one of its target reads showed
 * it). The gate is a net for a forgetful model, not a boundary: during a known version skew
 * it is off, and the pane and the band say so. `Target`: the line's publishes to check, one
 * entry per publish command in textual order, and the session's bound stream.
 */
export type GateInputs =
  | { readonly kind: 'NotPublish' }
  | { readonly kind: 'NoSurface' }
  | { readonly kind: 'NoProject' }
  | { readonly kind: 'NoJournalScript' }
  | { readonly kind: 'Outdated' }
  | { readonly kind: 'Target'; readonly targets: readonly [PublishTarget, ...PublishTarget[]]; readonly bound: BoundStream }

/** How a lead hold met its lead stream: as the command's target, or as the bound stream a target with no stream fell back to. */
export type LeadVia = 'Target' | 'Bound'

/**
 * Why a publish is held: its stream lacks the evidence `mr-opened` demands, the stream records
 * a briefed security pass and owes the built-in review (`SecurityReview`: a skipped run the
 * user may waive; `NotReady`: its newest verdict is not-ready; `BuiltinFinding`: a built-in
 * run found something, HUD ADR 0005, amendment B2), the stream is a lead stream, which takes
 * no go (HUD ADR 0005, amendment A3), or the journal could not be read.
 */
export type Hold =
  | { readonly kind: 'Unreviewed'; readonly head: PublishHead; readonly stream: StreamName }
  | { readonly kind: 'SecurityReview'; readonly head: PublishHead; readonly stream: StreamName }
  | { readonly kind: 'NotReady'; readonly head: PublishHead; readonly stream: StreamName }
  | { readonly kind: 'BuiltinFinding'; readonly head: PublishHead; readonly stream: StreamName }
  | { readonly kind: 'LeadStream'; readonly head: PublishHead; readonly stream: StreamName; readonly via: LeadVia }
  | { readonly kind: 'Unreadable'; readonly head: PublishHead; readonly failure: ReadFailure }

/** Why a command passes. `Outdated`: journal.py is older than the shipgate this HUD needs, so the gate is off. */
export type PassReason = 'NotPublish' | 'NoSurface' | 'NoProject' | 'NoJournalScript' | 'Outdated' | 'Authorized' | 'NoStream'

/** Every hold on a checked line, in textual order: at least one. */
export type Holds = readonly [Hold, ...Hold[]]

/** The gate's decision on one checked line: a pass, or a hold that names every publish command that holds. */
export type GateVerdict = { readonly kind: 'Pass'; readonly why: PassReason } | { readonly kind: 'Hold'; readonly holds: Holds }

/**
 * Every publish command in a shell line (`git push`, `gh pr create` or `gh pr new`,
 * `glab mr create` or `glab mr new`), in textual order (a heredoc body's after the rest of its
 * owner line), each with the directory it runs in and the ref it publishes; `clear` when the
 * line publishes nothing; `opaque` when it feeds text the scan cannot read to a shell and
 * publishes nothing the scan can read.
 *
 * One quote-aware pass (`scanFrom`) over the whole line. Outside quotes, `&&`, `||`, `;`, `|`, `&`, a newline,
 * `(` and `)` end a command. Inside single or double quotes nothing does: the quoted run is one
 * word and never a command, so `grep "git push" f` publishes nothing. An unquoted `$(…)`,
 * backtick or `<(…)` run stays part of its word and is read as a command line of its own. A
 * redirection ends a word, and it and its target are dropped (`git push>/dev/null`). A `#`
 * that starts a word comments out the rest of the line. A backslash before a newline continues
 * the line. A heredoc body (`<<EOF` up to the line `EOF`) is a command line only when the
 * command it is fed to is a shell (`bash <<EOF`). A literal string fed to a shell (`sh -c '…'`,
 * `eval '…'`, `bash <<< '…'`) is a command line too; text the scan cannot read fed to a shell
 * (`… | bash`, `sh -c "$X"`, `bash <(…)`) is opaque. Matching is on whole words, so
 * `git pushd`, `gh pr list` and `git stash push` do not match.
 *
 * The directory follows the shell: a `cd` that surely ran before the command (joined by `&&`,
 * `;` or a newline, not in a subshell, a pipeline, a background list or a compound command)
 * enters its directory, relative ones composed in order and an absolute one resetting; `git -C`
 * enters after it. A `cd` the scan cannot read, or one that may not have run, makes it
 * `Unreadable`.
 */
export function scanCommand(command: string): CommandScan {
  return scanFrom(command, SHELL_DIR)
}

/**
 * The gate's decision, total over GateInputs. Each publish command is judged on its own: its
 * target's stream decides (authorized passes, held holds `Unreviewed`, or the kind its reason
 * names, `streamVerdict`; a lead stream holds
 * `LeadStream`, a failed read holds `Unreadable`); a target with no stream (`NoStream`) or no
 * resolvable branch (`Unresolved`) falls back to `bound` the same way, and no bound stream
 * passes (`NoStream`). A lead stream carries no publish authorization, so its holds never pass
 * (HUD ADR 0005, amendment A). The line holds
 * when any command holds, and the hold names every command that holds, in textual order (one "Let
 * it through once" covers the line, so the person is asked about all of them); it passes only
 * when every command passes, `Authorized` when any was checked against a stream. A failed read
 * never passes; an outdated journal.py (`Outdated`) passes with nothing checked, as a missing
 * one does.
 */
export function gateVerdict(inputs: GateInputs): GateVerdict {
  switch (inputs.kind) {
    case 'NotPublish':
    case 'NoSurface':
    case 'NoProject':
    case 'NoJournalScript':
    case 'Outdated':
      return { kind: 'Pass', why: inputs.kind }
    case 'Target': {
      const [first, ...rest] = inputs.targets
      const judge = (publish: PublishTarget): PublishVerdict => targetVerdict(publish.command.head, publish.target, inputs.bound)
      return rest.reduce((line, publish) => lineVerdict(line, judge(publish)), judge(first))
    }
    default:
      return absurd(inputs)
  }
}

/** The verdict on publish commands checked so far: a pass on an authorized stream or on no stream, or every hold, in textual order. */
type PublishVerdict = { readonly kind: 'Pass'; readonly why: Extract<PassReason, 'Authorized' | 'NoStream'> } | { readonly kind: 'Hold'; readonly holds: Holds }

/** The line's verdict so far, with the next command's: the holds of both, in order; else an authorized pass; else no stream. */
function lineVerdict(line: PublishVerdict, next: PublishVerdict): PublishVerdict {
  if (line.kind === 'Hold') return next.kind === 'Hold' ? { kind: 'Hold', holds: [...line.holds, ...next.holds] } : line
  if (next.kind === 'Hold') return next
  return line.why === 'Authorized' ? line : next
}

/** One held command as a verdict. */
const holding = (hold: Hold): PublishVerdict => ({ kind: 'Hold', holds: [hold] })

/** The verdict on the target's stream; a target with no stream or no one branch defers to the bound stream. A lead stream holds. */
function targetVerdict(head: PublishHead, target: TargetBinding, bound: BoundStream): PublishVerdict {
  switch (target.kind) {
    case 'Stream':
      return streamVerdict(head, target.stream, target.publish)
    case 'LeadStream':
      return holding({ kind: 'LeadStream', head, stream: target.stream, via: 'Target' })
    case 'Unknown':
      return holding({ kind: 'Unreadable', head, failure: target.failure })
    case 'NoStream':
    case 'Unresolved':
      return boundVerdict(head, bound)
    default:
      return absurd(target)
  }
}

/** The verdict on the session's own stream: none passes, a lead stream and a failed read hold. */
function boundVerdict(head: PublishHead, bound: BoundStream): PublishVerdict {
  switch (bound.kind) {
    case 'Stream':
      return streamVerdict(head, bound.stream, bound.publish)
    case 'LeadStream':
      return holding({ kind: 'LeadStream', head, stream: bound.stream, via: 'Bound' })
    case 'None':
      return { kind: 'Pass', why: 'NoStream' }
    case 'Unknown':
      return holding({ kind: 'Unreadable', head, failure: bound.failure })
    default:
      return absurd(bound)
  }
}

/**
 * An authorized stream passes; a held one holds `Unreviewed` when it carries no reason (every
 * hold of a shipgate older than 0.61.0), else the kind its reason names (HUD ADR 0005,
 * amendment B2).
 */
function streamVerdict(head: PublishHead, stream: StreamName, publish: PublishAuthorization): PublishVerdict {
  switch (publish.kind) {
    case 'authorized':
      return { kind: 'Pass', why: 'Authorized' }
    case 'held':
      return holding(publish.reason === undefined ? { kind: 'Unreviewed', head, stream } : reasonHold(head, stream, publish.reason))
    default:
      return absurd(publish)
  }
}

/** The hold a held stream's reason names. */
function reasonHold(head: PublishHead, stream: StreamName, reason: PublishHoldReason): Hold {
  switch (reason) {
    case 'security-review':
      return { kind: 'SecurityReview', head, stream }
    case 'not-ready':
      return { kind: 'NotReady', head, stream }
    case 'builtin-finding':
      return { kind: 'BuiltinFinding', head, stream }
    default:
      return absurd(reason)
  }
}

// ---------------------------------------------------------------------------------------
// The scan: words and dirs
// ---------------------------------------------------------------------------------------

/**
 * One word as the shell reads it: its text with quotes removed. `isLiteral`: nothing in it
 * expands (no `$`, backtick, leading `~` or glob outside single quotes), so the text is what
 * the command gets. `isProcess`: it holds a process substitution, `<(…)` or `>(…)`.
 */
interface Word {
  readonly text: string
  readonly isLiteral: boolean
  readonly isProcess: boolean
}

/** The dir at a point of a line; null where no run gets (a `cd` is taken to succeed, so its failure branch is null). */
type Reach = CommandDir | null

/** The shell's own directory, the HEAD of a dir, a line that publishes nothing: the values with no payload. */
const SHELL_DIR: CommandDir = { kind: 'Shell' }
const HEAD: PublishedRef = { kind: 'Head' }
const CLEAR: CommandScan = { kind: 'clear' }

/** A dir, a ref or a line the scan cannot read, and why. */
const unreadable = (why: string): CommandDir => ({ kind: 'Unreadable', why })
const unresolved = (why: string): PublishedRef => ({ kind: 'Unresolved', why })
const opaque = (why: string): CommandScan => ({ kind: 'opaque', why })

/** Why a dir is unreadable when a `cd` before the command may or may not have entered it. */
const MAY_NOT_RUN = 'a `cd` before the command may not have run'
const RUNS_ON_FAILURE = 'the command runs only when a `cd` before it fails'
const IN_COMPOUND = 'a `cd` inside a compound command or a function may not run'
const PIPELINE_CD = 'a `cd` at the end of a pipeline runs in the shell or in a subshell, by shell'

/** Do two dirs name the same place? */
function isSameDir(a: CommandDir, b: CommandDir): boolean {
  switch (a.kind) {
    case 'Shell':
      return b.kind === 'Shell'
    case 'Path':
      return b.kind === 'Path' && b.path === a.path
    case 'Unreadable':
      return b.kind === 'Unreadable'
    default:
      return absurd(a)
  }
}

/** The dir a point is reached with by two runs: the one dir when they agree, else `Unreadable`. */
function joinDirs(a: Reach, b: Reach): Reach {
  if (a === null) return b
  if (b === null || isSameDir(a, b)) return a
  if (a.kind === 'Unreadable') return a
  return b.kind === 'Unreadable' ? b : unreadable(MAY_NOT_RUN)
}

/** `dir` after entering the literal `path`: an absolute path replaces it, a relative one joins it, an empty one leaves it. */
function enter(dir: CommandDir, path: string): CommandDir {
  if (path === '') return dir
  if (path.startsWith('/')) return { kind: 'Path', path }
  switch (dir.kind) {
    case 'Shell':
      return { kind: 'Path', path }
    case 'Path':
      return { kind: 'Path', path: `${dir.path.replace(/\/+$/, '')}/${path}` }
    case 'Unreadable':
      return dir
    default:
      return absurd(dir)
  }
}

/** The words after a command's options: those starting with `-` dropped, up to and with `--`; a lone `-` is an operand. */
function operandsOf(args: readonly Word[]): readonly Word[] {
  const end = args.findIndex(w => w.text === '--' || w.text === '-' || !w.text.startsWith('-'))
  if (end < 0) return []
  return args[end]?.text === '--' ? args.slice(end + 1) : args.slice(end)
}

/** The dir a `cd`, `pushd` or `popd` leaves, entered from `dir`; null when the command is none of them. */
function cdTo(command: readonly Word[], dir: CommandDir): CommandDir | null {
  const name = command[0]?.text.replace(/^\\/, '')
  if (name === 'popd') return unreadable('`popd` returns to a directory the scan cannot read')
  if (name !== 'cd' && name !== 'pushd') return null
  const operands = operandsOf(command.slice(1))
  const target = operands[0]
  if (target === undefined) return unreadable(`\`${name}\` with no directory goes to one the scan cannot read`)
  if (operands.length > 1) return unreadable(`\`${name}\` with two arguments`)
  if (target.text === '-') return unreadable('`cd -` returns to the previous directory')
  if (!target.isLiteral || target.text === '' || (name === 'pushd' && /^\+\d+$/.test(target.text))) {
    return unreadable(`\`${name}\` to a directory the scan cannot read`)
  }
  return enter(dir, target.text)
}

/** Words that move the command after them to another directory or repository: a wrapper's `-C` / `--chdir`, `GIT_DIR=`. */
const MOVES_DIR = /^(GIT_DIR=|GIT_WORK_TREE=|-C|-D|--chdir)/

/** The dir `git`'s global options leave, from `dir`: each `-C` entered in order; `--git-dir` or `--work-tree` name another repository. */
function gitDir(command: readonly Word[], dir: CommandDir): CommandDir {
  const options = command.slice(1, skipOptions(command.map(w => w.text), 1, GIT_VALUE_OPTIONS))
  if (options.some(w => /^--(git-dir|work-tree)(=|$)/.test(w.text))) return unreadable('`--git-dir` or `--work-tree` names another repository')
  return options.reduce<CommandDir>((at, word, index) => (word.text === '-C' ? enterWord(at, options[index + 1]) : at), dir)
}

/** `dir` after `git -C <word>`: a word the scan cannot read makes it `Unreadable`. */
function enterWord(dir: CommandDir, word: Word | undefined): CommandDir {
  if (word === undefined) return dir
  return word.isLiteral ? enter(dir, word.text) : unreadable('`git -C` names a directory the scan cannot read')
}

// ---------------------------------------------------------------------------------------
// The scan: what one command publishes
// ---------------------------------------------------------------------------------------

/** `git push` options that take the next word as their value, unless written `--opt=value`. */
const PUSH_VALUE_OPTIONS = new Set(['--repo', '-o', '--push-option', '--receive-pack', '--exec'])

/** `git push` options that push no one branch, and why. */
const PUSH_UNRESOLVED = new Map([
  ['--all', '`--all` pushes every branch'],
  ['--branches', '`--branches` pushes every branch'],
  ['--mirror', '`--mirror` pushes every ref'],
  ['--tags', '`--tags` pushes every tag'],
  ['--delete', '`--delete` is a deletion'],
  ['--prune', '`--prune` deletes remote branches'],
])

/** `git push`'s arguments as read so far: the operands (remote, refspecs), or why no one branch is pushed. */
interface PushArgs {
  readonly operands: readonly Word[]
  readonly why: string | null
}

/** Reads `git push`'s arguments from `at`. Options may follow operands (`git push origin --tags`) until `--`. */
function pushArgs(args: readonly Word[], at: number, isInOptions: boolean, read: PushArgs): PushArgs {
  const word = args[at]
  if (word === undefined || read.why !== null) return read
  const text = word.text
  if (!isInOptions || !text.startsWith('-') || text === '-') {
    return pushArgs(args, at + 1, isInOptions, { ...read, operands: [...read.operands, word] })
  }
  if (text === '--') return pushArgs(args, at + 1, false, read)
  if (text.startsWith('--')) {
    const why = PUSH_UNRESOLVED.get(text.split('=')[0] ?? text)
    if (why !== undefined) return { ...read, why }
    return pushArgs(args, at + (PUSH_VALUE_OPTIONS.has(text) ? 2 : 1), true, read)
  }
  // a cluster of short options (`-fu`): `-d` deletes; `-o` takes the rest, or the next word
  const letters = text.slice(1)
  const deletes = letters.indexOf('d')
  const option = letters.indexOf('o')
  if (deletes >= 0 && (option < 0 || deletes < option)) return { ...read, why: '`-d` is a deletion' }
  return pushArgs(args, at + (option === letters.length - 1 ? 2 : 1), true, read)
}

/** The ref one literal refspec publishes: its source branch (`+src:dst` gives `src`, `refs/heads/x` gives `x`). */
function refspecRef(refspec: string): PublishedRef {
  const spec = refspec.replace(/^\+/, '')
  if (spec === ':') return unresolved('`:` pushes every matching branch')
  const source = spec.split(':')[0] ?? ''
  if (source === '') return unresolved('an empty source deletes the remote branch: a deletion')
  if (source.includes('*')) return unresolved('a refspec pattern pushes every matching branch')
  // a revision suffix (`x~2`, `HEAD^`, `@{u}`) names a commit of the branch it starts from
  const revision = source.replace(/(~|\^|@\{).*$/, '')
  if (revision === '' || revision === 'HEAD' || revision === '@') return HEAD
  const name = revision.replace(/^refs\/heads\//, '')
  return name === '' ? unresolved('a refspec with an empty branch name') : { kind: 'Branch', name }
}

/** The ref `git push <args>` publishes: the HEAD with no refspec, one refspec's source branch, else Unresolved. */
function pushRef(args: readonly Word[]): PublishedRef {
  const read = pushArgs(args, 0, true, { operands: [], why: null })
  if (read.why !== null) return unresolved(read.why)
  // an unquoted `$X` may split into several words, flags among them
  if (read.operands.some(w => !w.isLiteral)) return unresolved('a `git push` argument the scan cannot read')
  if (read.operands.length > 2) return unresolved('several refspecs push several branches')
  const refspec = read.operands[1]
  return refspec === undefined ? HEAD : refspecRef(refspec.text)
}

/** The option of `gh pr create` / `glab mr create` that names the branch, the options that take a value, and the branch in its value. */
interface BranchOption {
  readonly short: string
  readonly long: string
  readonly valueOptions: ReadonlySet<string>
  readonly branchOf: (value: string) => string
}

/** `gh pr create --head <branch>` or `--head <owner>:<branch>`. */
const GH_HEAD: BranchOption = {
  short: '-H',
  long: '--head',
  valueOptions: new Set([
    ...['-a', '--assignee', '-B', '--base', '-b', '--body', '-F', '--body-file', '-l', '--label', '-m', '--milestone'],
    ...['-p', '--project', '-r', '--reviewer', '-T', '--template', '-t', '--title', '-R', '--repo', '--recover'],
  ]),
  branchOf: value => value.slice(value.indexOf(':') + 1),
}

/** `glab mr create --source-branch <branch>`. */
const GLAB_SOURCE: BranchOption = {
  short: '-s',
  long: '--source-branch',
  valueOptions: new Set([
    ...['-a', '--assignee', '-d', '--description', '-H', '--head', '-i', '--related-issue', '-l', '--label'],
    ...['-m', '--milestone', '--reviewer', '-b', '--target-branch', '--target-project', '-t', '--title', '-R', '--repo'],
  ]),
  branchOf: value => value,
}

/** The value of the last `option` from `at` (`-H x`, `--head x`, `--head=x`, `-Hx`); other options' values are skipped. */
function optionValue(args: readonly Word[], option: BranchOption, at: number, found: Word | null): Word | null {
  const word = args[at]
  if (word === undefined) return found
  const text = word.text
  if (text === option.short || text === option.long) return optionValue(args, option, at + 2, args[at + 1] ?? found)
  if (text.startsWith(`${option.long}=`)) return optionValue(args, option, at + 1, { ...word, text: text.slice(option.long.length + 1) })
  if (text.startsWith(option.short) && !text.startsWith('--')) {
    return optionValue(args, option, at + 1, { ...word, text: text.slice(option.short.length) })
  }
  return optionValue(args, option, at + (option.valueOptions.has(text) ? 2 : 1), found)
}

/** The ref `gh pr create` / `glab mr create` publishes: the named branch, else the HEAD. */
function optionRef(args: readonly Word[], option: BranchOption): PublishedRef {
  const value = optionValue(args, option, 0, null)
  if (value === null || value.text === '') return HEAD
  if (!value.isLiteral) return unresolved(`\`${option.long}\` names a branch the scan cannot read`)
  return { kind: 'Branch', name: option.branchOf(value.text) }
}

/** A publish command's head and the ref it publishes. */
interface Published {
  readonly head: PublishHead
  readonly ref: PublishedRef
}

/** The publish one command's words (wrappers dropped) start, or null. */
function publishOf(command: readonly Word[]): Published | null {
  const words = command.map(w => w.text)
  const program = nameOf(words[0] ?? '')
  if (program === 'git') {
    const verb = skipOptions(words, 1, GIT_VALUE_OPTIONS)
    if (words[verb] === 'push') return { head: 'git push', ref: pushRef(command.slice(verb + 1)) }
    // `git subtree push` publishes a split of HEAD; `git stash push` does not publish
    if (words[verb] === 'subtree' && words[skipOptions(words, verb + 1, GIT_VALUE_OPTIONS)] === 'push') return { head: 'git push', ref: HEAD }
    return null
  }
  if (program === 'gh' || program === 'glab') {
    const noun = skipOptions(words, 1, REPO_OPTIONS)
    if (words[noun] !== (program === 'gh' ? 'pr' : 'mr')) return null
    const verb = skipOptions(words, noun + 1, REPO_OPTIONS)
    if (words[verb] !== 'create' && words[verb] !== 'new') return null
    const args = command.slice(verb + 1)
    return program === 'gh' ? { head: 'gh pr create', ref: optionRef(args, GH_HEAD) } : { head: 'glab mr create', ref: optionRef(args, GLAB_SOURCE) }
  }
  return null
}

/** How a shell reads its arguments: `-c` runs a string, `-s` reads stdin; the first operand is the string, or else a script file. */
interface ShellArgs {
  readonly isString: boolean
  readonly readsStdin: boolean
  readonly operand: Word | null
}

/** Shell options that take the next word as their value. */
const SHELL_VALUE_OPTIONS = new Set(['-o', '+o', '-O', '+O', '--rcfile', '--init-file'])

/** Reads a shell's arguments from `at`. */
function shellArgs(args: readonly Word[], at: number, isString: boolean, readsStdin: boolean): ShellArgs {
  const word = args[at]
  if (word === undefined) return { isString, readsStdin, operand: null }
  const text = word.text
  if (text === '--' || text === '-') return { isString, readsStdin, operand: args[at + 1] ?? null }
  if (text === '--command') return { isString: true, readsStdin, operand: args[at + 1] ?? null }
  if (text.startsWith('--command=')) return { isString: true, readsStdin, operand: { ...word, text: text.slice('--command='.length) } }
  if (SHELL_VALUE_OPTIONS.has(text)) return shellArgs(args, at + 2, isString, readsStdin)
  if (text.startsWith('--')) return shellArgs(args, at + 1, isString, readsStdin)
  if (/^[-+][A-Za-z]+$/.test(text)) {
    // a cluster of short options (`-lc`, `-eo pipefail`): `-c` runs a string, `-s` reads stdin, `o` takes a value
    const letters = text.slice(1)
    const isSet = text.startsWith('-')
    const next = at + (/[oO]/.test(letters) ? 2 : 1)
    return shellArgs(args, next, isString || (isSet && letters.includes('c')), readsStdin || (isSet && letters.includes('s')))
  }
  return { isString, readsStdin, operand: word }
}

/** Text fed to a shell, read as a line of its own: what it publishes, else clear when literal, else opaque. */
function fedScan(name: string, text: Word, dir: CommandDir): CommandScan {
  const inner = scanFrom(text.text, dir)
  if (inner.kind !== 'clear') return inner
  return text.isLiteral ? CLEAR : opaque(`\`${name}\` runs text the scan cannot read`)
}

/** What a shell (or `source`) runs: its `-c` string, its here-string, a process substitution, or text piped to it. */
function shellScan(program: string, args: readonly Word[], hereStrings: readonly Word[], isFed: boolean, dir: CommandDir): CommandScan {
  const read = shellArgs(args, 0, false, false)
  if (read.isString) return read.operand === null ? CLEAR : fedScan(`${program} -c`, read.operand, dir)
  const hereString = hereStrings[0]
  if (hereString !== undefined) return fedScan(program, hereString, dir)
  if (read.operand?.isProcess === true) return opaque(`\`${program}\` runs a process substitution`)
  const isStdin = read.readsStdin || read.operand === null || read.operand.text === '/dev/stdin'
  return isStdin && isFed ? opaque(`text fed to \`${program}\` on stdin`) : CLEAR
}

/** One command's words: the leading assignments, shell words and wrappers, and the command they run. */
interface SplitCommand {
  readonly prefix: readonly Word[]
  readonly command: readonly Word[]
}

/** Splits one command's words where `unwrap` finds the command. */
function splitCommand(words: readonly Word[]): SplitCommand {
  const start = words.length - unwrap(words.map(w => w.text)).length
  return { prefix: words.slice(0, start), command: words.slice(start) }
}

/** What one command does: it publishes (with its dir), it runs text fed to a shell, or it is clear. */
function commandScan(words: readonly Word[], hereStrings: readonly Word[], isFed: boolean, dir: CommandDir): CommandScan {
  const { prefix, command } = splitCommand(words)
  const published = publishOf(command)
  if (published !== null) {
    const moved = prefix.some(w => MOVES_DIR.test(w.text))
    const at = moved ? unreadable('a wrapper or an assignment moves the command to another directory or repository') : dir
    return { kind: 'publishes', commands: [{ head: published.head, dir: published.head === 'git push' ? gitDir(command, at) : at, ref: published.ref }] }
  }
  const program = nameOf(command[0]?.text ?? '')
  if (SHELLS.has(program) || program === 'source' || program === '.') return shellScan(program, command.slice(1), hereStrings, isFed, dir)
  if (program === 'eval') {
    const args = command.slice(1)
    return fedScan('eval', { text: args.map(w => w.text).join(' '), isLiteral: args.every(w => w.isLiteral), isProcess: false }, dir)
  }
  return CLEAR
}

/** Keywords that open a compound command whose body may not run, and those that close one. */
const OPENS = new Set(['if', 'while', 'until', 'for', 'case', 'select'])
const CLOSES = new Set(['fi', 'done', 'esac'])
const LEADING_KEYWORDS = new Set([...OPENS, ...CLOSES, 'then', 'elif', 'else', 'do', 'function', 'time', 'coproc', '!', '{', '}'])

/** The compound commands a segment's leading keywords open and close, and whether it defines a function. */
interface Keywords {
  readonly opens: number
  readonly closes: number
  readonly hasFunction: boolean
}

/** The keywords a segment starts with. */
function keywordsOf(words: readonly Word[]): Keywords {
  const end = words.findIndex(w => !LEADING_KEYWORDS.has(w.text))
  const lead = end < 0 ? words : words.slice(0, end)
  return {
    opens: lead.filter(w => OPENS.has(w.text)).length,
    closes: lead.filter(w => CLOSES.has(w.text)).length,
    hasFunction: lead.some(w => w.text === 'function'),
  }
}

/** Shell words that open a command without being it: dropped from the front of a segment. */
const SHELL_WORDS = new Set(['if', 'then', 'else', 'elif', 'do', 'while', 'until', '{', '}', '!', 'coproc'])

/** Words that run the command after them: dropped from the front of a segment, with their options. */
const WRAPPERS = new Set([
  'env',
  'command',
  'sudo',
  'nohup',
  'time',
  'xargs',
  'exec',
  'builtin',
  'timeout',
  'nice',
  'ionice',
  'stdbuf',
  'caffeinate',
  'doas',
  'chronic',
])

/** A wrapper's options that take the next word as their value. */
const WRAPPER_VALUE_OPTIONS: Record<string, readonly string[]> = {
  sudo: ['-u', '-g', '-D', '-h', '-p', '-U', '-r', '-t', '-C', '--user', '--group'],
  env: ['-u', '-C', '-S', '-P', '--chdir', '--unset'],
  exec: ['-a'],
  doas: ['-u', '-C'],
  xargs: ['-I', '-n', '-L', '-P', '-d', '-E', '-s', '-a', '--max-args', '--max-procs'],
  timeout: ['-k', '-s', '--signal', '--kill-after'],
  nice: ['-n', '--adjustment'],
  ionice: ['-c', '-n', '-p', '-t'],
  stdbuf: ['-i', '-o', '-e'],
  caffeinate: ['-t', '-w'],
}

/** A wrapper's positional words after its options, before the command (`timeout 60 git push`). */
const WRAPPER_ARGUMENTS: Record<string, number> = { timeout: 1 }

/** Shells: they run a `-c` string, a script file, or the text on their stdin. */
const SHELLS = new Set(['bash', 'sh', 'zsh', 'dash', 'ksh', 'fish'])

/** Commands that run the text fed to them: their heredoc bodies are command lines too. */
const TEXT_RUNNERS = new Set([...SHELLS, 'eval', 'source', '.'])

const ASSIGNMENT = /^[A-Za-z_][A-Za-z0-9_]*=/

/** A redirection at the front of a segment (`>out`, `2>/dev/null`, `<in`, `&>log`). */
const REDIRECTION = /^\d*[<>&]+/

/** A redirection operator standing alone (`>`, `2>`, `>&`): its target is the next word. */
const REDIRECTION_OPERATOR = /^\d*[<>]+&?$/

/** A program as named: its basename, one leading backslash dropped (`/usr/bin/git`, `\git` → `git`). */
const nameOf = (word: string): string => word.replace(/^\\/, '').split('/').pop() ?? ''

/** git's global options that take the next word as their value, unless written `--opt=value`. */
const GIT_VALUE_OPTIONS = new Set(['-C', '-c', '--git-dir', '--work-tree', '--namespace', '--config-env', '--super-prefix'])
const REPO_OPTIONS = new Set(['-R', '--repo'])

/**
 * The words of a segment with its leading assignments, redirections, shell words and wrappers
 * (and their options) dropped. `command -v` / `command -V` looks a name up and runs nothing:
 * no words.
 */
function unwrap(words: readonly string[]): string[] {
  let i = 0
  while (i < words.length) {
    const raw = words[i] ?? ''
    if (REDIRECTION_OPERATOR.test(raw) || raw === 'function') {
      i += 2 // the operator and its target; `function` and the function's name
      continue
    }
    if (ASSIGNMENT.test(raw) || REDIRECTION.test(raw) || SHELL_WORDS.has(raw)) {
      i += 1
      continue
    }
    const word = nameOf(raw)
    if (!WRAPPERS.has(word)) break
    if (word === 'command' && (words[i + 1] === '-v' || words[i + 1] === '-V')) return []
    const takesValue = WRAPPER_VALUE_OPTIONS[word] ?? []
    i += 1
    while (i < words.length && (words[i] ?? '').startsWith('-')) {
      i += takesValue.includes(words[i] ?? '') ? 2 : 1
    }
    i += WRAPPER_ARGUMENTS[word] ?? 0
  }
  return words.slice(i)
}

/** Does a heredoc's command run its body: a shell, or `eval`, after the leading words? */
function feedsShell(owner: readonly string[]): boolean {
  if (owner.some(w => nameOf(w) === 'eval')) return true
  return TEXT_RUNNERS.has(nameOf(unwrap(owner)[0] ?? ''))
}

/** The index of the first non-option word from `start`; `valueOptions` also skip their value. */
function skipOptions(words: readonly string[], start: number, valueOptions: ReadonlySet<string>): number {
  let i = start
  while (i < words.length && (words[i] ?? '').startsWith('-')) {
    i += valueOptions.has(words[i] ?? '') ? 2 : 1
  }
  return i
}

/** A separator as the dir state reads it; `end` is the line's end. */
type Separator = '&&' | '||' | '|' | ';' | '&' | '\n' | '(' | ')' | 'end'

/** Where one command ends and the next begins, outside quotes, and the separator it is (`|&` pipes). Longest first. */
const SEPARATORS: readonly (readonly [string, Separator])[] = [
  ['&&', '&&'],
  ['||', '||'],
  ['|&', '|'],
  [';', ';'],
  ['|', '|'],
  ['&', '&'],
  ['\n', '\n'],
  ['(', '('],
  [')', ')'],
]

/** How the next element joins the one before: it starts an and-or list, follows `&&` or `||`, or is piped into. */
type Join = 'list' | 'and' | 'or' | 'pipe'

/** The join a separator leaves for the element after it. */
const JOIN_AFTER: Readonly<Record<Separator, Join>> = {
  '&&': 'and',
  '||': 'or',
  '|': 'pipe',
  ';': 'list',
  '&': 'list',
  '\n': 'list',
  '(': 'list',
  ')': 'list',
  end: 'list',
}

/**
 * One list level of `scanFrom`'s pass (the line, or a `( … )` subshell) and the dir state the
 * and-or rules thread through it. Mutable: part of the pass's documented state.
 */
interface Frame {
  /** The dir the current and-or list started in: where a `… &` leaves the shell. */
  entry: Reach
  /** The dir after the last pipeline when it succeeded, and when it failed. */
  ok: Reach
  fail: Reach
  /** `ok` and `fail` before the current pipeline, which its `&&` or `||` combines with. */
  priorOk: Reach
  priorFail: Reach
  /** How the current pipeline joined its and-or list. */
  chain: 'list' | 'and' | 'or'
  /** The dir the current pipeline started in, and how many of its elements have closed. */
  pipeIn: Reach
  pipeLength: number
  /** How the next element joins. */
  join: Join
  /** A `( … )` element that closed and waits for its separator. */
  hasOpenGroup: boolean
}

const newFrame = (start: CommandDir): Frame => ({
  entry: start,
  ok: start,
  fail: null,
  priorOk: start,
  priorFail: null,
  chain: 'list',
  pipeIn: start,
  pipeLength: 0,
  join: 'list',
  hasOpenGroup: false,
})

/** Starts the frame's next pipeline from `input`, joined by `chain`. Part of `scanFrom`'s pass: mutates the frame. */
function startPipeline(frame: Frame, chain: Frame['chain'], input: Reach): Reach {
  frame.priorOk = frame.ok
  frame.priorFail = frame.fail
  frame.chain = chain
  frame.pipeIn = input
  frame.pipeLength = 0
  return input
}

/** Opens the frame's next element: the dir it starts in, by the join before it. Part of `scanFrom`'s pass: mutates the frame. */
function openElement(frame: Frame): Reach {
  switch (frame.join) {
    case 'pipe':
      return frame.pipeIn
    case 'list':
      frame.entry = joinDirs(frame.ok, frame.fail)
      return startPipeline(frame, 'list', frame.entry)
    case 'and':
      return startPipeline(frame, 'and', frame.ok)
    case 'or':
      return startPipeline(frame, 'or', frame.fail)
    default:
      return absurd(frame.join)
  }
}

/**
 * The dirs a pipeline leaves on success and on failure. A lone `cd` enters its dir and is taken
 * to succeed; a `cd` at a pipeline's end may run in the shell (zsh) or in a subshell (bash);
 * anything else leaves the dir it started in.
 */
function pipelineEnd(input: Reach, length: number, cd: CommandDir | null): readonly [Reach, Reach] {
  if (input === null) return [null, null]
  if (cd === null) return [input, input]
  if (length === 1) return [cd, null]
  const lost = unreadable(PIPELINE_CD)
  return [lost, lost]
}

/**
 * Closes the frame's open element at `separator`: `cd` is the dir it enters, if it is a `cd`.
 * `|` continues the pipeline; else the pipeline ends and joins its and-or list, and `&` sends
 * the list to the background, leaving the dir it started in. Part of `scanFrom`'s pass: mutates
 * the frame.
 */
function closeElement(frame: Frame, cd: CommandDir | null, separator: Separator): void {
  frame.hasOpenGroup = false
  frame.pipeLength += 1
  frame.join = JOIN_AFTER[separator]
  if (separator === '|') return
  const [ok, fail] = pipelineEnd(frame.pipeIn, frame.pipeLength, cd)
  frame.ok = frame.chain === 'or' ? joinDirs(frame.priorOk, ok) : ok
  frame.fail = frame.chain === 'and' ? joinDirs(frame.priorFail, fail) : fail
  if (separator === '&') {
    frame.ok = frame.entry
    frame.fail = null
  }
}

/** A segment while the pass reads it. Mutable: part of `scanFrom`'s pass. */
interface SegmentDraft {
  readonly words: Word[]
  readonly substitutions: string[]
  readonly hereStrings: Word[]
  /** A process substitution is its stdin (`bash < <(…)`). */
  isFedProcess: boolean
  /** The dir it runs in, set when it ends: a heredoc fed to it runs there too. */
  dir: CommandDir
}

const draftSegment = (dir: CommandDir): SegmentDraft => ({ words: [], substitutions: [], hereStrings: [], isFedProcess: false, dir })

/** A heredoc waiting for its body: the terminator, `<<-` (leading tabs stripped), the segment it feeds. */
interface Heredoc {
  readonly terminator: string
  readonly stripsTabs: boolean
  readonly owner: SegmentDraft
}

/** What the next word is: an argument, a redirection's target (an input one may be a process substitution), or a here-string. */
type WordRole = 'argument' | 'target' | 'input' | 'hereString'

/**
 * The end of a command substitution opened at `start` (just past `$(` or a backtick): the
 * index of its closing `)` (depth counted, quoted text skipped) or backtick; the line's end
 * when unclosed.
 */
function substitutionEnd(line: string, start: number, backtick: boolean): number {
  let depth = 1
  let quote: string | null = null
  for (let i = start; i < line.length; i += 1) {
    const ch = line[i]
    if (ch === '\\') {
      i += 1
      continue
    }
    if (backtick) {
      if (ch === '`') return i
      continue
    }
    if (quote !== null) {
      if (ch === quote) quote = null
    } else if (ch === '"' || ch === "'") quote = ch
    else if (ch === '(') depth += 1
    else if (ch === ')') {
      depth -= 1
      if (depth === 0) return i
    }
  }
  return line.length
}

/** The heredoc terminator word at `i` (after `<<` / `<<-` and blanks), quotes and backslashes dropped, and where it ends. */
function terminatorAt(line: string, start: number): { word: string; end: number } {
  let i = start
  while (line[i] === ' ' || line[i] === '\t') i += 1
  let word = ''
  let quote: string | null = null
  for (; i < line.length; i += 1) {
    const ch = line[i] ?? ''
    if (quote !== null) {
      if (ch === quote) quote = null
      else word += ch
    } else if (ch === '"' || ch === "'") quote = ch
    else if (ch === '\\') continue
    else if (/[\s;&|()<>`]/.test(ch)) break
    else word += ch
  }
  return { word, end: i }
}

/**
 * The scan of `command` run from `start`: `scanCommand`'s pass (its doc says what it reads),
 * also run on the text a line feeds to a shell or a substitution, from the dir that text runs in.
 *
 * STATEFUL EXCEPTION (HUD ADR 0006): a tokenizer. It reads the line one character at a time and
 * keeps the word, the segment, the heredocs waiting for their bodies, the dir frames, and the
 * publish commands and opaque parts read so far, in local mutable state (`startPipeline`,
 * `openElement` and `closeElement` mutate a frame of it). Nothing outside the pass sees that
 * state; every helper it calls on a finished word or segment is pure.
 */
function scanFrom(command: string, start: CommandDir): CommandScan {
  const line = command.replace(/\\\r?\n/g, ' ')
  let text: string | null = null
  let isLiteral = true
  let isProcess = false
  let role: WordRole = 'argument'
  let segment = draftSegment(start)
  let heredocs: Heredoc[] = []
  let frame = newFrame(start)
  const outer: Frame[] = []
  let compoundDepth = 0
  let hasFunction = false
  const opaques: string[] = []
  const published: PublishCommand[] = []

  /** A scan of a part of the line: its publish commands join the line's, in order; an opaque part is remembered. */
  const note = (scan: CommandScan): void => {
    switch (scan.kind) {
      case 'publishes':
        published.push(...scan.commands)
        return
      case 'opaque':
        opaques.push(scan.why)
        return
      case 'clear':
        return
      default:
        return absurd(scan)
    }
  }

  const endWord = (): void => {
    if (text === null) return
    const word: Word = { text, isLiteral, isProcess }
    if (role === 'argument') segment.words.push(word)
    else if (role === 'hereString') segment.hereStrings.push(word)
    else if (role === 'input' && isProcess) segment.isFedProcess = true
    role = 'argument'
    text = null
    isLiteral = true
    isProcess = false
  }

  /** Ends the segment at `separator`: notes what it publishes, then moves the dir state past it. */
  const endSegment = (separator: Separator): void => {
    endWord()
    role = 'argument'
    const built = segment
    segment = draftSegment(start)
    const isEmpty = built.words.length === 0 && built.substitutions.length === 0 && built.hereStrings.length === 0
    if (frame.hasOpenGroup) {
      // a `( … )` element ends here; words after it (a syntax error) count as a command of their own
      closeElement(frame, null, isEmpty ? separator : ';')
    }
    if (isEmpty) return
    const isPiped = frame.join === 'pipe'
    const dir = openElement(frame) ?? unreadable(RUNS_ON_FAILURE)
    built.dir = dir
    // a substitution runs before the segment's command, in the segment's dir
    for (const inner of built.substitutions) note(scanFrom(inner, dir))
    const keywords = keywordsOf(built.words)
    compoundDepth = Math.max(0, compoundDepth + keywords.opens - keywords.closes)
    hasFunction = hasFunction || keywords.hasFunction
    note(commandScan(built.words, built.hereStrings, isPiped || built.isFedProcess, dir))
    const entered = cdTo(splitCommand(built.words).command, dir)
    closeElement(frame, entered !== null && (compoundDepth > 0 || hasFunction) ? unreadable(IN_COMPOUND) : entered, separator)
  }

  let i = 0
  while (i < line.length) {
    const ch = line[i] ?? ''
    if (ch === "'" || ch === '"') {
      // a quoted run: one word (joined with what touches it), never cut, never a command; in
      // double quotes an unescaped `$` or backtick still expands
      let j = i + 1
      let quoted = ''
      while (j < line.length && line[j] !== ch) {
        if (ch === '"' && line[j] === '\\' && j + 1 < line.length) j += 1
        else if (ch === '"' && (line[j] === '$' || line[j] === '`')) isLiteral = false
        quoted += line[j] ?? ''
        j += 1
      }
      text = (text ?? '') + quoted
      i = j + 1
      continue
    }
    if (ch === '\\') {
      text = (text ?? '') + (line[i + 1] ?? '')
      i += 2
      continue
    }
    if (line.startsWith('<<<', i)) {
      endWord()
      role = 'hereString'
      i += 3
      continue
    }
    if (line.startsWith('<<', i)) {
      endWord()
      const dash = line[i + 2] === '-' ? 1 : 0
      const { word: terminator, end } = terminatorAt(line, i + 2 + dash)
      if (terminator) heredocs.push({ terminator, stripsTabs: dash === 1, owner: segment })
      i = end
      continue
    }
    if (ch === '#' && text === null) {
      // a comment: the rest of the line, up to (not past) the newline
      const cut = line.indexOf('\n', i)
      i = cut < 0 ? line.length : cut
      continue
    }
    if (line.startsWith('$(', i) || ch === '`' || ((ch === '<' || ch === '>') && line[i + 1] === '(')) {
      // a command or process substitution: part of its word, its text a command line read
      // when the segment ends (it runs in the segment's dir, before the segment's command)
      const isBacktick = ch === '`'
      const open = isBacktick ? 1 : 2
      const close = substitutionEnd(line, i + open, isBacktick)
      segment.substitutions.push(line.slice(i + open, close))
      isProcess = isProcess || (ch !== '$' && !isBacktick)
      text = (text ?? '') + line.slice(i, close + 1)
      isLiteral = false
      i = close + 1
      continue
    }
    if (ch === '<' || ch === '>' || line.startsWith('&>', i)) {
      // a redirection: a digit run before it (`2>`) is its fd, not a word; the operator and
      // its target are dropped (`>`, `>>`, `>&2`, `<in`, `<>`, `>|`, `&>log`)
      if (text !== null && /^\d+$/.test(text)) text = null
      endWord()
      i += 1
      while (i < line.length && /[<>&|]/.test(line[i] ?? '')) i += 1
      role = ch === '<' ? 'input' : 'target'
      continue
    }
    const separator = SEPARATORS.find(([mark]) => line.startsWith(mark, i))
    if (separator !== undefined) {
      const [mark, op] = separator
      if (op === '(' && /^\(\s*\)/.test(line.slice(i))) {
        // `f()`: a function definition; its body runs when called, if ever
        endSegment(';')
        hasFunction = true
        i = line.indexOf(')', i) + 1
        continue
      }
      endSegment(op)
      if (op === '(') {
        // a subshell: an element of the list around it, with a list of its own inside
        const input = openElement(frame) ?? unreadable(RUNS_ON_FAILURE)
        frame.hasOpenGroup = true
        outer.push(frame)
        frame = newFrame(input)
      }
      if (op === ')') frame = outer.pop() ?? frame
      i += mark.length
      if (op === '\n' && heredocs.length > 0) {
        for (const heredoc of heredocs) {
          const body: string[] = []
          while (i <= line.length) {
            const cut = line.indexOf('\n', i)
            const next = cut < 0 ? line.length : cut
            const bodyLine = line.slice(i, next)
            i = next + 1
            if ((heredoc.stripsTabs ? bodyLine.replace(/^\t+/, '') : bodyLine) === heredoc.terminator) break
            body.push(bodyLine)
            if (cut < 0) break
          }
          if (feedsShell(heredoc.owner.words.map(w => w.text))) note(scanFrom(body.join('\n'), heredoc.owner.dir))
        }
        heredocs = []
      }
      continue
    }
    if (/\s/.test(ch)) endWord()
    else {
      // an unquoted `$`, glob, brace or leading `~` expands: the word is not literal
      if (ch === '$' || /[*?[{}]/.test(ch) || (ch === '~' && text === null)) isLiteral = false
      text = (text ?? '') + ch
    }
    i += 1
  }
  endSegment('end')
  // a publish anywhere wins over an opaque part
  const [first, ...rest] = published
  if (first !== undefined) return { kind: 'publishes', commands: [first, ...rest] }
  return opaques[0] !== undefined ? opaque(opaques[0]) : CLEAR
}

/** The head of the first publish command in a shell line (`scanCommand`), or null: the gate's fail-closed `.catch` reads it. */
export function publishCommandOf(command: string): PublishHead | null {
  const scan = scanCommand(command)
  return scan.kind === 'publishes' ? scan.commands[0].head : null
}

/**
 * What `mr-opened` demands (shipgate ADR 0015), as the rule computes it (FR-018): the newest
 * verdict since the last `task-done` is ready, a forced ready left out, or the user's approval,
 * still in force. The approval carries a `source` marker that only the user's own paths write.
 * The rows that end it are the journal's to name (shipgate ADR 0023, amendment B): the HUD
 * reads only `publish`.
 */
const MISSING =
  'a `review-verdict` with `verdict: ready` that is the newest verdict since the last `task-done` (a forced one does not count), ' +
  'or the user\'s approval: a `gate-decision` with `gate: publish`, `raised_by: user`, ' +
  '`decision: publish` and the marker `source: dialog` or `source: shell`, still in force: it ends at the stream\'s next `task-done`, ' +
  'when the stream is suspended, finished or started again, and when the user answers a later go question with anything but an exact go'

/**
 * Where the user's word on a held publish is taken: "Approve publishing" in the gate's own
 * dialog, or the user's own `!` command; never a record the model writes (HUD ADR 0010).
 */
const USER_DECIDES =
  'or stop and ask the user: only they approve a publish, with "Approve publishing" in the dialog this gate shows ' +
  '(it records the `gate-decision` with `source: dialog`) or with their own `!` command (`source: shell`); ' +
  'that approval is never recorded on their behalf. Then run the command again.'

/**
 * Why no go opens a publish on a lead stream (HUD ADR 0005, amendment A5). The lead texts name
 * the user's `!` command generically: never a command line with the stream's name in it.
 */
const LEAD_NO_GO = 'A lead stream takes no go, so no review verdict and no approval opens a publish there (shipgate ADR 0053, amendment A).'

/**
 * Where a publish that fell back to a bound lead stream runs instead. The fallback serves a
 * target with no stream and one with no single branch alike (`NoStream`, `Unresolved`).
 */
const LEAD_BOUND_WAY =
  'This gate could not tie the command to the branch of one work stream, so it checked the stream this session is bound to. ' +
  "In the checkout of the work stream it belongs to, the command publishes on that stream's go; the user's own `!` command also runs it."

/**
 * A publish of a lead stream's own branch. The text promises nothing about another gate: which
 * gate runs first is not known, and shipgate checks the branch of the command's directory, not
 * the published one, so the claim it can make is the one true in every case.
 */
const LEAD_TARGET_WAY =
  "For a publish of a lead stream's own branch, \"Let it through once\" passes this gate only: another gate may still hold the command, " +
  "and the user's own `!` command runs it."

/** A lead hold: a publish held because its stream, or the bound stream it fell back to, is a lead stream. */
type LeadHold = Extract<Hold, { readonly kind: 'LeadStream' }>

/** The lead holds of a line, in textual order. */
const leadHoldsOf = (holds: Holds): readonly LeadHold[] => holds.flatMap(hold => (hold.kind === 'LeadStream' ? [hold] : []))

/** Does the line hold a publish on a lead stream? */
const hasLeadHold = (holds: Holds): boolean => leadHoldsOf(holds).length > 0

/** The streams a lead hold of the line names: no approval and no review step is offered for them. */
const leadStreamsOf = (holds: Holds): ReadonlySet<StreamName> => new Set(leadHoldsOf(holds).map(hold => hold.stream))

/** What the texts say about a line's lead holds: why no go opens them, then the way out for each way the lead stream was met. */
function leadClauses(holds: Holds): string {
  const leads = leadHoldsOf(holds)
  const ways = [...(leads.some(hold => hold.via === 'Bound') ? [LEAD_BOUND_WAY] : []), ...(leads.some(hold => hold.via === 'Target') ? [LEAD_TARGET_WAY] : [])]
  return [LEAD_NO_GO, ...ways].join(' ')
}

/** What a hold is about: the stream that lacks the evidence, the lead stream, or the failure that kept the journal from being read (D14: never a stale stream). */
function subjectOf(hold: Hold): string {
  switch (hold.kind) {
    case 'Unreviewed':
    case 'SecurityReview':
    case 'NotReady':
    case 'BuiltinFinding':
      return `stream ${hold.stream}`
    case 'LeadStream':
      return `stream ${hold.stream}, a lead stream`
    case 'Unreadable':
      return `the stream of the branch it publishes: the journal could not be read (${failureText(hold.failure)})`
    default:
      return absurd(hold)
  }
}

/** One held command as the texts name it: its head, and its stream or the failure. */
const heldCommand = (hold: Hold): string => `\`${hold.head}\` for ${subjectOf(hold)}`

/** `a`, `a and b`, `a, b and c`. */
const andList = (items: readonly [string, ...string[]]): string => {
  const last = items[items.length - 1] ?? items[0]
  return items.length === 1 ? items[0] : `${items.slice(0, -1).join(', ')} and ${last}`
}

/**
 * What the gate did to a line, and what publishing needs. One hold keeps the one-command
 * wording (`holds \`git push\` for stream a`); several are listed in textual order, each held
 * command with its stream or its failure (`holds this line: \`git push\` for stream a;
 * \`git push\` for stream b`). A line with a lead hold says what the other holds need, only when
 * there are any, then why no go opens a lead stream (HUD ADR 0005, amendment A5).
 */
function heldText(verb: 'holds' | 'refused', holds: Holds): string {
  if (hasSecurityHold(holds)) return securityHeldText(verb, holds)
  if (hasLeadHold(holds)) return leadHeldText(verb, holds)
  return `${heldSentence(verb, holds)} Publishing needs ${MISSING}${holds.length === 1 ? '' : ', on each stream'}.`
}

/**
 * The held commands as one sentence: the one-command wording for one hold, else every held
 * command in textual order. A work stream's hold (unreviewed, security review, not-ready,
 * finding) on a stream that a lead hold of the same line names (two journal reads that
 * disagree on its kind) is named as the lead stream it is.
 */
function heldSentence(verb: 'holds' | 'refused', holds: Holds): string {
  const leads = leadStreamsOf(holds)
  const named = (hold: Hold): string => {
    const stream = workStreamOf(hold)
    return stream !== null && leads.has(stream) ? `\`${hold.head}\` for stream ${stream}, a lead stream` : heldCommand(hold)
  }
  const [first, ...rest] = holds
  return rest.length === 0 ? `shipgate-hud ${verb} ${named(first)}.` : `shipgate-hud ${verb} this line: ${holds.map(named).join('; ')}.`
}

/** `heldText` for a line with a lead hold: the held commands, what an unreviewed work stream needs (when the line holds one), the lead clauses. */
function leadHeldText(verb: 'holds' | 'refused', holds: Holds): string {
  // the evidence `mr-opened` demands is named for a work stream held for want of it, never for a lead stream or an unread journal
  const others = unreviewedStreams(holds).length > 0 ? [`Publishing on a stream that is no lead stream needs ${MISSING}.`] : []
  return [heldSentence(verb, holds), ...others, leadClauses(holds)].join(' ')
}

/**
 * What the dialog shows the person: the plugin, each held command with its stream (or why the
 * journal could not be read), what is missing. One answer covers the whole line, so every
 * held command is named.
 */
export function holdReason(holds: Holds): string {
  return heldText('holds', holds)
}

/** What the model may do about a held stream: the one record it may write itself. */
const REVIEW_STEP = 'finish the review and record its verdict with `journal.py append --type review-verdict` (`verdict: ready`)'

/** What the model may do about a journal it could not read: never a verdict for a stream nobody read (D14). */
const READ_STEP = 'find out why the journal could not be read and fix that'

/** What the model may do about a publish that fell back to a bound lead stream: no record, the work stream's own checkout. */
const LEAD_BOUND_STEP = "run the command in the checkout of the work stream it belongs to, where that stream's go works"

/** What the model may do about a publish of a lead stream's own branch: no record opens it, so check that the branch is the one meant. */
const LEAD_TARGET_STEP = "check that the command names the branch you meant: a work stream's branch publishes on that stream's go"

/**
 * Where the user's word on a lead hold is taken: no approval exists for a lead stream, so only
 * "Let it through once" or the user's own `!` command (HUD ADR 0005, amendment A5).
 */
const LEAD_USER_DECIDES =
  'A lead stream takes no approval: the user can let the line through once in the dialog this gate shows, or run the command with their own `!` command. ' +
  'Never record a go on their behalf.'

/** The model's way out on a line of lead holds with no unreviewed work stream: the user. */
const LEAD_ASK = 'or stop and ask the user.'

/**
 * The streams held for want of a review, each once, in textual order: the streams "Approve
 * publishing" records on. A stream that a lead hold of the same line names is left out, so
 * no answer records on a lead stream even when two journal reads disagree on its kind.
 */
export const unreviewedStreams = (holds: Holds): readonly StreamName[] => {
  const leads = leadStreamsOf(holds)
  return [...new Set(holds.flatMap(hold => (hold.kind === 'Unreviewed' && !leads.has(hold.stream) ? [hold.stream] : [])))]
}

/** What the model may do about one held command. */
function stepOf(hold: Hold): string {
  switch (hold.kind) {
    case 'Unreviewed':
      return REVIEW_STEP
    case 'LeadStream':
      return hold.via === 'Bound' ? LEAD_BOUND_STEP : LEAD_TARGET_STEP
    case 'Unreadable':
      return READ_STEP
    case 'SecurityReview':
      return SECURITY_STEP
    case 'NotReady':
      return NOT_READY_STEP
    case 'BuiltinFinding':
      return FINDING_STEP
    default:
      return absurd(hold)
  }
}

/** `for stream a, <step>` or `for each of stream a and stream b, <step>`; none when no stream. */
function streamsStep(streams: readonly StreamName[], step: string): readonly string[] {
  const [stream, ...others] = streams.map(name => `stream ${name}`)
  return stream === undefined ? [] : [`for ${others.length === 0 ? '' : 'each of '}${andList([stream, ...others])}, ${step}`]
}

/**
 * What the model may do about a line of holds: the review of each held stream, named; the
 * built-in run, the fix round and the run on the fix commit, each for its streams, named; the
 * read, once, when one failed; each lead step, once.
 */
function lineSteps(holds: Holds): readonly string[] {
  const review = streamsStep(unreviewedStreams(holds), REVIEW_STEP)
  const security = streamsStep(securityStreamsOf(holds, 'SecurityReview'), SECURITY_STEP)
  const notReady = streamsStep(securityStreamsOf(holds, 'NotReady'), NOT_READY_STEP)
  const finding = streamsStep(securityStreamsOf(holds, 'BuiltinFinding'), FINDING_STEP)
  const read = holds.some(hold => hold.kind === 'Unreadable') ? [READ_STEP] : []
  const lead = [...new Set(leadHoldsOf(holds).map(stepOf))]
  return [...review, ...security, ...notReady, ...finding, ...read, ...lead]
}

/** What the model may do, as one clause: one hold's step as before, or the line's steps. */
function stepsOf(holds: Holds): string {
  const [first, ...rest] = holds
  const steps = (rest.length === 0 ? [stepOf(first)] : lineSteps(holds)).join('; ')
  return `${steps.charAt(0).toUpperCase()}${steps.slice(1)}`
}

/**
 * What the model reads on a deny: each held command with what its stream lacks (or why the
 * journal could not be read), and the one record it may write itself. The user's approval is
 * recorded by the gate's dialog ("Approve publishing") or by their own `!` command, never on
 * their behalf. An unreadable journal sends the model to the read, never to a verdict for a
 * stream nobody read (D14). A lead hold adds no approval: on a line of lead holds the model
 * asks the user, who lets it through once or runs their own `!` command (HUD ADR 0005,
 * amendment A5).
 */
export function denyReason(holds: Holds): string {
  if (hasSecurityHold(holds)) return securityDenyReason(holds)
  if (!hasLeadHold(holds)) return `${heldText('refused', holds)} ${stepsOf(holds)}, ${USER_DECIDES}`
  const ask = canApprove(holds) ? USER_DECIDES : LEAD_ASK
  return `${heldText('refused', holds)} ${stepsOf(holds)}, ${ask} ${LEAD_USER_DECIDES}`
}

/** The deny reason when the hook itself failed: a publish command is refused, never let through. */
export const FAIL_CLOSED =
  'shipgate-hud refused this publish command: its publish gate failed before it could check the journal. ' +
  'Run the command again; if it keeps failing, ask the user.'

// ---------------------------------------------------------------------------------------
// The security-review, not-ready and finding holds (HUD ADR 0005, amendment B)
// ---------------------------------------------------------------------------------------

/** A hold for a stream's briefed security pass. */
type SecurityKind = Extract<Hold, { readonly kind: 'SecurityReview' | 'NotReady' | 'BuiltinFinding' }>['kind']

/** The security kind of a hold, or null for a hold of another kind. */
function securityKindOf(hold: Hold): SecurityKind | null {
  switch (hold.kind) {
    case 'SecurityReview':
    case 'NotReady':
    case 'BuiltinFinding':
      return hold.kind
    case 'Unreviewed':
    case 'LeadStream':
    case 'Unreadable':
      return null
    default:
      return absurd(hold)
  }
}

/** The work stream a hold names: the stream of an unreviewed or a security hold; null for a lead hold or an unread journal. */
function workStreamOf(hold: Hold): StreamName | null {
  switch (hold.kind) {
    case 'Unreviewed':
    case 'SecurityReview':
    case 'NotReady':
    case 'BuiltinFinding':
      return hold.stream
    case 'LeadStream':
    case 'Unreadable':
      return null
    default:
      return absurd(hold)
  }
}

/** Does the line hold a publish for a stream's security review? */
const hasSecurityHold = (holds: Holds): boolean => holds.some(hold => securityKindOf(hold) !== null)

/** The streams the holds of `kind` name, each once, in textual order, a stream that a lead hold of the line names left out. */
function securityStreamsOf(holds: Holds, kind: SecurityKind): readonly StreamName[] {
  const leads = leadStreamsOf(holds)
  return [
    ...new Set(
      holds.flatMap(hold => {
        const stream = securityKindOf(hold) === kind ? workStreamOf(hold) : null
        return stream === null || leads.has(stream) ? [] : [stream]
      }),
    ),
  ]
}

/**
 * "Let it through once" on a line held for a security review passes this gate only. The text
 * promises nothing about another gate, as 0.14.2's `LEAD_TARGET_WAY` does: shipgate checks the
 * branch of the command's directory, not the published one, so another gate may or may not hold.
 */
const ONCE_THIS_GATE = 'passes this gate only: another gate may still hold the command.'

/**
 * Does a security line name "Let it through once" for this gate only? Not when a target lead
 * hold of the line already does (`LEAD_TARGET_WAY`): the clause shows once in a text.
 */
const namesOnceThisGate = (holds: Holds): boolean => hasSecurityHold(holds) && !leadHoldsOf(holds).some(hold => hold.via === 'Target')

/** The streams as the subject of a sentence: `Stream a`, `Stream a and stream b`. */
const subjectList = ([first, ...rest]: readonly [StreamName, ...StreamName[]]): string => {
  const list = andList([`stream ${first}`, ...rest.map(name => `stream ${name}`)])
  return `${list.charAt(0).toUpperCase()}${list.slice(1)}`
}

/** What a group of security holds of one kind says: the streams, what the journal records on them, and the way forward. */
function securityClause(holds: Holds, kind: SecurityKind): readonly string[] {
  const [first, ...rest] = securityStreamsOf(holds, kind)
  if (first === undefined) return []
  const one = rest.length === 0
  const subject = `${subjectList([first, ...rest])} ${one ? 'records' : 'each record'} a briefed security pass`
  switch (kind) {
    case 'SecurityReview': {
      const way = canWaive(holds)
        ? `"${WAIVE}" in the dialog this gate shows, or the user's own \`!\` command`
        : `the user's own \`!\` command; the dialog this gate shows offers "${WAIVE}" only on a line held for the built-in review alone`
      return [
        `${subject} and no ready built-in \`/security-review\` verdict since the last \`task-done\`. ` +
          `Publishing there needs that verdict, or the user's waiver of the built-in run: ${way}.`,
      ]
    }
    case 'NotReady':
      return [
        `${subject}, and ${one ? 'its' : 'the'} newest \`review-verdict\` since the last \`task-done\` is not-ready. ` +
          'No waiver applies: publishing there waits for a fix round (the fix, its `task-done`, the re-review and a new built-in `/security-review` run on the fix commit), ' +
          'or a new ready verdict that closes the finding as a false positive, a built-in one when the built-in `/security-review` found it.',
      ]
    case 'BuiltinFinding':
      return [
        `${subject}, and a built-in \`/security-review\` run found something and no ready built-in verdict came after it. ` +
          'No waiver applies: publishing there waits for a ready built-in `/security-review` run on the fix commit; a false positive is closed as rejected in that ready verdict.',
      ]
    default:
      return absurd(kind)
  }
}

/** The user's own `!` command, named once on a line that holds a finding: no answer of the dialog records past it. */
const FINDING_BANG = "The command still runs with the user's own `!` command."

/**
 * `heldText` for a line that holds for a stream's security review: the held commands; what an
 * unreviewed work stream needs (when the line holds one); each security kind with its streams
 * and its way forward; the lead clauses when the line holds a lead stream.
 */
function securityHeldText(verb: 'holds' | 'refused', holds: Holds): string {
  const [first, ...rest] = unreviewedStreams(holds).map(name => `stream ${name}`)
  const unreviewed = first === undefined ? [] : [`Publishing on ${andList([first, ...rest])} needs ${MISSING}.`]
  const bang = holdsVerdictOrFinding(holds) ? [FINDING_BANG] : []
  const lead = hasLeadHold(holds) ? [leadClauses(holds)] : []
  return [
    heldSentence(verb, holds),
    ...unreviewed,
    ...securityClause(holds, 'SecurityReview'),
    ...securityClause(holds, 'NotReady'),
    ...securityClause(holds, 'BuiltinFinding'),
    ...bang,
    ...lead,
  ].join(' ')
}

/** The `security_review` a built-in run's `review-verdict` carries, as the steps name it. */
const BUILTIN_REVIEW = '`"security_review": {"kind": "builtin", "ref": "<sha>", "files": <n>}`'

/** What the model may do about a skipped built-in run: run it and record its verdict. */
const SECURITY_STEP =
  'run the built-in `/security-review` on the commit and record its verdict with `journal.py append --type review-verdict` and ' +
  `${BUILTIN_REVIEW} (a finding is a not-ready verdict and a fix round)`

/** What the model may do about a not-ready verdict: the fix round, or a ready verdict that closes a false positive (a built-in one when the built-in run found it). */
const NOT_READY_STEP =
  'fix the finding in a fix round: the fix, its `task-done`, the re-review and the built-in `/security-review` on the fix commit; ' +
  'if the finding is a false positive, record a new ready verdict that closes it as rejected, ' +
  `with the built-in run's ${BUILTIN_REVIEW} when the built-in \`/security-review\` found it`

/** What the model may do about an open built-in finding: a ready built-in run on the fix commit. */
const FINDING_STEP =
  `run the built-in \`/security-review\` on the fix commit and record its ready verdict with ${BUILTIN_REVIEW}; ` +
  'if its finding is a false positive, close it as rejected in that ready verdict'

/** Where the user's waiver of a skipped built-in run is taken: the dialog's waiver answer, or the user's own `!` command; never a record the model writes (FR-016). */
const WAIVER_DECIDES =
  'or stop and ask the user: only they waive the built-in run, with "Publish without the built-in review" in the dialog this gate shows ' +
  '(it records a `gate-decision` with `gate: security-review` and `source: dialog`) or with their own `!` command; ' +
  'a waiver or a go is never recorded on their behalf. Then run the command again.'

/** The model's way out on a line held for a security review with no recording answer: the user. */
const SECURITY_ASK = 'or stop and ask the user. Never record a go, a verdict or a waiver on their behalf.'

/** The approval of 0.14.2 on a line that also holds for a security review: it records no waiver. */
const NO_WAIVER_RECORD = 'A waiver is never recorded on their behalf either.'

/**
 * `denyReason` for a line that holds for a stream's security review: the held commands and
 * their ways forward, the model's steps, the user's word (the approval when offered, else the
 * waiver when offered, else the user alone), the lead clause when the line holds a lead
 * stream, and "Let it through once" for this gate only, unless a target lead hold already says it.
 */
function securityDenyReason(holds: Holds): string {
  const ask = canApprove(holds) ? `${USER_DECIDES} ${NO_WAIVER_RECORD}` : canWaive(holds) ? WAIVER_DECIDES : SECURITY_ASK
  const lead = hasLeadHold(holds) ? [LEAD_USER_DECIDES] : []
  const once = namesOnceThisGate(holds) ? [`"${ONCE}" in the dialog this gate shows ${ONCE_THIS_GATE}`] : []
  return [`${heldText('refused', holds)} ${stepsOf(holds)}, ${ask}`, ...lead, ...once].join(' ')
}

// ---------------------------------------------------------------------------------------
// The dialog's answers, and the approval it records (HUD ADR 0010)
// ---------------------------------------------------------------------------------------

/** The dialog's labels: refuse the line, let it through and record nothing, or approve publishing and record it. */
export const REFUSE = 'Refuse'
export const ONCE = 'Let it through once'
export const APPROVE = 'Approve publishing'
export const WAIVE = 'Publish without the built-in review'

/**
 * The person's answer to a held line. `Refuse`: also a dismissed dialog, a run with no one to
 * ask, free text, or a label the dialog did not offer. `Once`: pass, record nothing. `Approve`:
 * record the approval on each held stream, then pass. `Waive`: record the user's waiver of
 * the built-in security review on each stream a security-review hold names, then pass (HUD ADR
 * 0005, amendment B3).
 */
export type HoldAnswer = 'Refuse' | 'Once' | 'Approve' | 'Waive'

/**
 * Does the line hold a not-ready hold or a finding hold: a newest verdict that is not-ready, or
 * an open built-in finding? No recording answer passes such a line (HUD ADR 0005, amendment B4).
 */
const holdsVerdictOrFinding = (holds: Holds): boolean => holds.some(hold => securityKindOf(hold) === 'NotReady' || securityKindOf(hold) === 'BuiltinFinding')

/**
 * Does the dialog offer "Approve publishing"? Only when a hold names a stream that lacks
 * review (an unreadable journal has none to record on), and no hold of the line is a finding:
 * a recording answer passes the whole line (HUD ADR 0005, amendment B4).
 */
export const canApprove = (holds: Holds): boolean => unreviewedStreams(holds).length > 0 && !holdsVerdictOrFinding(holds)

/**
 * The labels the dialog offers for `holds`, in order: `Refuse`, `Let it through once`, then
 * at most one recording answer: `Approve publishing` when `canApprove`, else `Publish without
 * the built-in review` when `canWaive`.
 */
export const holdOptions = (holds: Holds): readonly string[] => {
  if (canApprove(holds)) return [REFUSE, ONCE, APPROVE]
  return canWaive(holds) ? [REFUSE, ONCE, WAIVE] : [REFUSE, ONCE]
}

/** The answer a chosen label means, among the labels offered for `holds` (`holdOptions`): any other text refuses. */
export function holdAnswerOf(holds: Holds, label: string): HoldAnswer {
  if (label === ONCE) return 'Once'
  if (label === APPROVE && canApprove(holds)) return 'Approve'
  return label === WAIVE && canWaive(holds) ? 'Waive' : 'Refuse'
}

/**
 * What "Approve publishing" records, on a line that offers it. Beside a security-review hold it
 * also says that the answer lets the whole line through this gate and records no waiver there
 * (review F8). A line with no security-review hold keeps 0.14.2's clause.
 */
function approveClause(holds: Holds): string {
  const named = (streams: readonly StreamName[]): string | null => {
    const [first, ...rest] = streams.map(name => `stream ${name}`)
    return first === undefined ? null : andList([first, ...rest])
  }
  const approved = named(unreviewedStreams(holds))
  if (approved === null) return ''
  const waivable = named(waivedStreams(holds))
  return waivable === null
    ? `"${APPROVE}" records your approval on ${approved}; `
    : `"${APPROVE}" records your approval on ${approved} and lets the whole line through this gate; it records no waiver for ${waivable}; `
}

/**
 * The dialog's question: the hold (`holdReason`), what each passing answer records, then the
 * ask. A recording answer is named only when it is offered. On a line that holds for a
 * stream's security review, "Let it through once" passes this gate only.
 */
export function holdQuestion(holds: Holds): string {
  const recorded = (label: string, what: string, streams: readonly StreamName[]): string => {
    const [first, ...rest] = streams.map(name => `stream ${name}`)
    return first === undefined ? '' : `"${label}" records your ${what} on ${andList([first, ...rest])}; `
  }
  const approve = canApprove(holds) ? approveClause(holds) : ''
  const waive = canWaive(holds) ? recorded(WAIVE, 'waiver of the built-in run', waivedStreams(holds)) : ''
  const once = namesOnceThisGate(holds) ? `"${ONCE}" records nothing and ${ONCE_THIS_GATE}` : `"${ONCE}" records nothing.`
  return `${holdReason(holds)} ${approve}${waive}${once} Let it through?`
}

/** One approval the dialog records: the held stream, and the held commands on it, each once, in textual order. */
export interface Approval {
  readonly stream: StreamName
  readonly heads: readonly [PublishHead, ...PublishHead[]]
}

/** One approval per held stream (`unreviewedStreams`), in textual order. Empty when no hold names a stream, or when the dialog offers no approval (`canApprove`). */
export function approvalsOf(holds: Holds): readonly Approval[] {
  if (!canApprove(holds)) return []
  return unreviewedStreams(holds).flatMap(stream => {
    const [head, ...rest] = [...new Set(holds.flatMap(hold => (hold.kind === 'Unreviewed' && hold.stream === stream ? [hold.head] : [])))]
    return head === undefined ? [] : [{ stream, heads: [head, ...rest] }]
  })
}

/**
 * The payload of one approval: a user publish decision with the dialog's marker (shipgate ADR
 * 0015), and a short question that names the held commands. Well under journal.py's 1 KB cap.
 */
export function approvalData(approval: Approval): string {
  return JSON.stringify({
    gate: 'publish',
    decision: 'publish',
    raised_by: 'user',
    mode: 'ask',
    source: 'dialog',
    question: `${andList(approval.heads)} held by the shipgate-hud publish gate`,
  })
}

/**
 * The environment an approval run sets, so journal.py records the session that approved
 * (HUD ADR 0010 and shipgate ADR 0005, both amended for #46). A mod's `$.process.run` child
 * gets the host process's own environment, not this session's id: none, or the id of the
 * session whose shell started this one (a teammate started from its lead's shell). journal.py
 * reads the session from that variable alone, so the run always sets it: this session's id,
 * or blank when the engine cannot say, which journal.py records as no session.
 */
export const approvalEnv = (sessionId: string | null): Readonly<Record<string, string>> => ({ CLAUDE_CODE_SESSION_ID: sessionId ?? '' })

/** The journal.py arguments that record one approval: a `gate-decision` on its stream, by the user. */
export const approvalArgs = (approval: Approval): readonly string[] => [
  'append',
  '--stream',
  approval.stream,
  '--type',
  'gate-decision',
  '--actor',
  'user',
  '--data',
  approvalData(approval),
]

/**
 * The streams a security-review hold names, each once, in textual order: the streams "Publish
 * without the built-in review" records on. A stream that a lead hold of the same line names is
 * left out (HUD ADR 0005, amendment B3).
 */
export const waivedStreams = (holds: Holds): readonly StreamName[] => securityStreamsOf(holds, 'SecurityReview')

/**
 * Does the dialog offer "Publish without the built-in review"? Only when every hold of the
 * line is a security-review hold: a recording answer passes the whole line (amendment B4).
 * Then `waivedStreams` is not empty.
 */
export const canWaive = (holds: Holds): boolean => holds.every(hold => securityKindOf(hold) === 'SecurityReview') && waivedStreams(holds).length > 0

/** One waiver the dialog records: the stream a security-review hold names, and the held commands on it, each once, in textual order. */
export interface Waiver {
  readonly stream: StreamName
  readonly heads: readonly [PublishHead, ...PublishHead[]]
}

/** One waiver per stream of `waivedStreams`, in textual order. Empty when none, or when the dialog offers no waiver (`canWaive`). */
export function waiversOf(holds: Holds): readonly Waiver[] {
  if (!canWaive(holds)) return []
  return waivedStreams(holds).flatMap(stream => {
    const [head, ...rest] = [...new Set(holds.flatMap(hold => (hold.kind === 'SecurityReview' && hold.stream === stream ? [hold.head] : [])))]
    return head === undefined ? [] : [{ stream, heads: [head, ...rest] }]
  })
}

/**
 * The payload of one waiver: the user's waiver of the built-in review with the dialog's marker
 * (shipgate ADR 0023, amendment C3; FR-016), and a short question that names the held
 * commands. Well under journal.py's 1 KB cap.
 */
export function waiverData(waiver: Waiver): string {
  return JSON.stringify({
    gate: 'security-review',
    decision: 'waived',
    raised_by: 'user',
    mode: 'ask',
    source: 'dialog',
    question: `${andList(waiver.heads)} without the built-in /security-review, from the shipgate-hud publish gate`,
  })
}

/**
 * The journal.py arguments that record one waiver: a `gate-decision` on its stream, by the user.
 * The stream rides in one `--stream=<name>` argument, as shipgate's `_suggest` prints it, so a
 * name that starts with `-` is never read as an option (review F1).
 */
export const waiverArgs = (waiver: Waiver): readonly string[] => [
  'append',
  `--stream=${waiver.stream}`,
  '--type',
  'gate-decision',
  '--actor',
  'user',
  '--data',
  waiverData(waiver),
]
