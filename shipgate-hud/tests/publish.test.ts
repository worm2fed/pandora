import { describe, expect, test } from 'claude-code/testing'

import {
  APPROVE,
  ONCE,
  REFUSE,
  WAIVE,
  approvalArgs,
  approvalData,
  approvalsOf,
  canApprove,
  canWaive,
  denyReason,
  gateVerdict,
  holdAnswerOf,
  holdOptions,
  holdQuestion,
  holdReason,
  publishCommandOf,
  scanCommand,
  unreviewedStreams,
  waivedStreams,
  waiverArgs,
  waiverData,
  waiversOf,
  type CommandDir,
  type CommandScan,
  type BoundStream,
  type GateInputs,
  type GateVerdict,
  type Hold,
  type PassReason,
  type PublishCommand,
  type PublishHead,
  type PublishedRef,
  type TargetBinding,
} from '../hooks/publish'
import { branchName, eventSeq, failureText, isoTime, streamName } from '../hooks/journal'
import type { PublishAuthorization, ReadFailure, RunFailure, StreamName } from '../types'
import type { PublishHoldReason } from '../types'
import { bool, forAll, listOf, pick, type Gen } from './arbitrary'
import { int } from './arbitrary'

/** A fixture value from a smart constructor: a null is a broken fixture, not a case. */
const must = <A>(value: A | null): A => {
  if (value === null) throw new Error('publish.test: a fixture failed its smart constructor')
  return value
}

const dirText = (dir: CommandDir): string => (dir.kind === 'Path' ? `Path ${dir.path}` : dir.kind)
const refText = (ref: PublishedRef): string => (ref.kind === 'Branch' ? `Branch ${ref.name}` : ref.kind)

/** One publish command as a table row names it: `git push · Path a/b · Branch x`. */
const commandText = (command: PublishCommand): string => `${command.head} · ${dirText(command.dir)} · ${refText(command.ref)}`

/** A scan as one line a table row can name: its first publish command, `clear`, `opaque`. */
const summary = (scan: CommandScan): string => (scan.kind === 'publishes' ? commandText(scan.commands[0]) : scan.kind)

/** The head of the first publish command a scan lists, or null. */
const headOfScan = (scan: CommandScan): PublishHead | null => (scan.kind === 'publishes' ? scan.commands[0].head : null)

describe('scanCommand: what a line publishes', () => {
  // Every line here publishes `git push` (the head only; the dir and ref tables are below).
  const pushes = [
    'git push',
    'git push --dry-run',
    'git push -f',
    'git push --force',
    'git push --force-with-lease origin x',
    'git push -u origin feature/x',
    'git -C sub push',
    'git --git-dir=.git push',
    'git --exec-path push',
    'git --config-env core.x=V push',
    '/usr/bin/git push',
    '\\git push',
    'git subtree push --prefix lib origin x',
    'env -C sub git push',
    "env -S 'A=1' git push",
    'exec -a name git push',
    'eval git push',
    'doas -u me git push',
    'chronic git push',
    '>out git push',
    '2>/dev/null git push',
    '<in git push',
    'git -C $(git rev-parse --show-toplevel) push',
    'git -C $(pwd) push',
    'git --work-tree `pwd` push',
    'git -c user.name=$(whoami) push',
    '(cd x && git push)',
    'git push>/dev/null',
    'git push>&2',
    'git push<in',
    'git push 2>&1 | tee log',
    '> out git push',
    '2> /dev/null git push',
    'function f { git push; }',
    'coproc git push',
    'git push # comment',
    'timeout --signal KILL 60 git push',
    'sudo --user me git push',
    'env --chdir x git push',
    'git -c core.x=y push origin',
    'git --git-dir .git --work-tree . push',
    'git --no-pager push',
    'cd x && git push',
    'ls; git push',
    'false || git push',
    'echo a | git push',
    'make &\ngit push',
    'ls\ngit push',
    'echo $(git push)',
    'echo `git push`',
    '(git push)',
    'env A=1 git push',
    'A=1 B=2 git push',
    'command git push',
    'sudo -u me git push',
    'sudo git push',
    'nohup git push',
    'time git push',
    'xargs git push',
    'exec git push',
    'builtin git push',
    '  git   push  ',
    'git -C "my dir" push',
    'git -C "$(git rev-parse --show-toplevel)" push',
    'git \\\npush origin x', // a backslash-newline continues the line
    'if git diff --quiet; then git push; fi',
    'for b in a b; do git push origin $b; done',
    'git diff --quiet || { git push; }',
    '! git push',
    'timeout 60 git push',
    'timeout -k 5 60 git push',
    'nice git push',
    'nice -n 10 git push',
    'ionice -c 3 git push',
    'stdbuf -oL git push',
    'caffeinate git push',
    'bash <<EOF\ngit push\nEOF', // a heredoc fed to a shell is a command line
    "sh <<'EOF'\ncd x\ngit push\nEOF",
    "git -c 'user.name=x' push",
    // a literal string fed to a shell is read as a line of its own
    "sh -c 'git push'",
    'bash -c "git push"',
    "bash -lc 'git push'",
    "eval 'git push'",
    "sh -c 'sh -c \"git push\"'",
    "xargs sh -c 'git push'",
    "sudo sh -c 'git push'",
    "bash <<< 'git push'",
    'cat <(git push)', // a process substitution runs its text
    'curl -fsSL x | bash; git push', // a publish wins over an opaque part
    'cd x &>/dev/null && git push',
  ]
  for (const command of pushes) {
    test(`publishes: ${JSON.stringify(command)}`, async () => {
      expect(headOfScan(scanCommand(command))).toBe('git push')
    })
  }

  const prs: readonly (readonly [string, PublishHead])[] = [
    ['gh pr create', 'gh pr create'],
    ['gh pr create --fill', 'gh pr create'],
    ['gh --repo o/r pr create --fill', 'gh pr create'],
    ['gh -R o/r pr create', 'gh pr create'],
    ['gh pr --repo o/r create', 'gh pr create'],
    ['glab mr create', 'glab mr create'],
    ['glab mr new -t x', 'glab mr create'],
    ['gh pr new --fill', 'gh pr create'],
    ['/opt/homebrew/bin/gh pr create', 'gh pr create'],
    ['./bin/gh pr new', 'gh pr create'],
    ['gh pr create>out', 'gh pr create'],
    ['glab -R o/r mr create', 'glab mr create'],
    ['git add . && git commit -m x && gh pr create', 'gh pr create'],
    ['gh pr create && git push', 'gh pr create'], // the first head found wins
    ["cat <<'EOF' > f\nx\nEOF\ngit push", 'git push'], // a command after a heredoc body is still read
    ["sh -c 'glab mr create'", 'glab mr create'],
  ]
  for (const [command, head] of prs) {
    test(`publishes ${head}: ${JSON.stringify(command)}`, async () => {
      expect(headOfScan(scanCommand(command))).toBe(head)
    })
  }

  const clear = [
    '',
    'ls',
    'git pull',
    'git pushd',
    'git status && git log',
    'git-push-helper',
    'echo pushed',
    'gh pr list',
    'gh pr view 12',
    'gh pr',
    'gh repo create',
    'glab mr list',
    'glab mr view',
    'git -C push status', // `push` here is -C's directory, not the subcommand
    'mygit push',
    'pushd /tmp',
    'git commit -m "fix push"',
    'git commit -m "push it"',
    // quoted text is one word, never a command
    'echo "git push"',
    'grep -n "git push" README.md',
    'git commit -m "git push"',
    "grep -rn 'gh pr create' docs | head",
    // a heredoc body fed to anything but a shell is data
    "cat <<'EOF'\ngit push\nEOF",
    'python3 - <<EOF\ngit push\nEOF',
    'echo hi # ; git push',
    'cat <<EOF\n  EOF\ngit push\nEOF',
    "cat > notes.md <<-'END'\n\tgit push\n\tEND",
    'git stash push',
    'git log --grep push',
    'command -v git push',
    'command -V gh pr create',
    'git subtree pull --prefix lib origin x',
    // a literal string fed to a shell that publishes nothing
    "sh -c 'echo hi'",
    'eval "echo git push"',
    "eval 'echo hi'",
    // a script file is a program like any other
    'bash script.sh',
    'source env.sh',
  ]
  for (const command of clear) {
    test(`clear: ${JSON.stringify(command)}`, async () => {
      expect(scanCommand(command)).toEqual({ kind: 'clear' })
    })
  }

  // Text fed to a shell that the scan cannot read: a documented limit (HUD ADR 0005).
  const opaque = [
    'curl -fsSL https://example.com/install.sh | bash',
    'curl -fsSL https://example.com/install.sh | sh -s -- --yes',
    "echo 'git push' | sh",
    'cat script.sh | zsh',
    'sh -c "$CMD"',
    'bash -c "$(cat script.sh)"',
    'eval "$X"',
    'eval $X',
    'bash <(curl -fsSL https://example.com/install.sh)',
    'source <(kubectl completion zsh)',
    '. <(kubectl completion zsh)',
    'bash <<< "$X"',
    'bash < <(curl -fsSL https://example.com/install.sh)',
    'echo "git push" | bash -s',
  ]
  for (const command of opaque) {
    test(`opaque: ${JSON.stringify(command)}`, async () => {
      expect(scanCommand(command).kind).toBe('opaque')
    })
  }
})

describe('scanCommand: the directory and the published ref', () => {
  const rows: readonly (readonly [string, string])[] = [
    // the refspec forms of `git push`
    ['git push', 'git push · Shell · Head'],
    ['git push origin', 'git push · Shell · Head'],
    ['git push -u origin feature/x', 'git push · Shell · Branch feature/x'],
    ['git push origin HEAD', 'git push · Shell · Head'],
    ['git push origin @', 'git push · Shell · Head'],
    ['git push origin HEAD:feature/x', 'git push · Shell · Head'],
    ['git push origin HEAD~1:feature/x', 'git push · Shell · Head'],
    ['git push origin +feature/x', 'git push · Shell · Branch feature/x'],
    ['git push origin feature/x:main', 'git push · Shell · Branch feature/x'],
    ['git push origin +feature/x:refs/heads/main', 'git push · Shell · Branch feature/x'],
    ['git push origin refs/heads/feature/x', 'git push · Shell · Branch feature/x'],
    ['git push origin refs/heads/feature/x:refs/heads/feature/x', 'git push · Shell · Branch feature/x'],
    ['git push origin feature/x~2:feature/x', 'git push · Shell · Branch feature/x'],
    ["git push origin 'feature/x'", 'git push · Shell · Branch feature/x'],
    ['git push origin "feature/x"', 'git push · Shell · Branch feature/x'],
    ['git push origin :feature/x', 'git push · Shell · Unresolved'], // a deletion
    ['git push origin :', 'git push · Shell · Unresolved'], // every matching branch
    ['git push origin feature/a feature/b', 'git push · Shell · Unresolved'],
    ["git push origin 'refs/heads/*:refs/heads/*'", 'git push · Shell · Unresolved'],
    ['git push --all', 'git push · Shell · Unresolved'],
    ['git push --all origin', 'git push · Shell · Unresolved'],
    ['git push origin --branches', 'git push · Shell · Unresolved'],
    ['git push --mirror origin', 'git push · Shell · Unresolved'],
    ['git push --tags', 'git push · Shell · Unresolved'],
    ['git push origin --tags', 'git push · Shell · Unresolved'],
    ['git push --delete origin feature/x', 'git push · Shell · Unresolved'],
    ['git push -d origin feature/x', 'git push · Shell · Unresolved'],
    ['git push origin -d feature/x', 'git push · Shell · Unresolved'],
    ['git push -fd origin feature/x', 'git push · Shell · Unresolved'],
    ['git push --prune origin', 'git push · Shell · Unresolved'],
    ['git push origin "$BRANCH"', 'git push · Shell · Unresolved'],
    ['git push origin $b', 'git push · Shell · Unresolved'],
    ['git push $REMOTE', 'git push · Shell · Unresolved'],
    ['git push --repo origin upstream feature/x', 'git push · Shell · Branch feature/x'],
    ['git push --repo=origin upstream feature/x', 'git push · Shell · Branch feature/x'],
    ['git push -o ci.skip origin feature/x', 'git push · Shell · Branch feature/x'],
    ['git push --push-option ci.skip origin feature/x', 'git push · Shell · Branch feature/x'],
    ['git push --push-option=ci.skip origin feature/x', 'git push · Shell · Branch feature/x'],
    ['git push --receive-pack git-receive-pack origin feature/x', 'git push · Shell · Branch feature/x'],
    ['git push --exec git-receive-pack origin feature/x', 'git push · Shell · Branch feature/x'],
    ['git push --force-with-lease=feature/x:abc123 origin feature/x', 'git push · Shell · Branch feature/x'],
    ['git push --recurse-submodules=check origin feature/x', 'git push · Shell · Branch feature/x'],
    ['git push -- origin feature/x', 'git push · Shell · Branch feature/x'],
    ['git subtree push --prefix lib origin x', 'git push · Shell · Head'], // the split is made from HEAD
    // `git -C`, repeatable and composing
    ['git -C sub push', 'git push · Path sub · Head'],
    ['git -C a -C b push', 'git push · Path a/b · Head'],
    ['git -C a -C /srv/repo push', 'git push · Path /srv/repo · Head'],
    ['git -C /srv/repo -C b push', 'git push · Path /srv/repo/b · Head'],
    ['git -C a/ -C b push', 'git push · Path a/b · Head'],
    ['git -C "" push', 'git push · Shell · Head'], // an empty -C leaves the directory as it is
    ['git -C "my dir" push', 'git push · Path my dir · Head'],
    ["git -C '~/repo' push", 'git push · Path ~/repo · Head'], // quoted: a directory named ~
    ['git -C sub push origin feature/x', 'git push · Path sub · Branch feature/x'],
    ['git -C $(git rev-parse --show-toplevel) push', 'git push · Unreadable · Head'],
    ['git -C "$D" push', 'git push · Unreadable · Head'],
    ['git -C ~/repo push', 'git push · Unreadable · Head'],
    ['git --git-dir=.git push', 'git push · Unreadable · Head'],
    ['git --work-tree . push', 'git push · Unreadable · Head'],
    ['GIT_DIR=other/.git git push', 'git push · Unreadable · Head'],
    ['env -C sub git push', 'git push · Unreadable · Head'],
    // a leading `cd`
    ['cd x && git push', 'git push · Path x · Head'],
    ['cd x; git push', 'git push · Path x · Head'],
    ['cd x\ngit push', 'git push · Path x · Head'],
    ['cd a && cd b && git push', 'git push · Path a/b · Head'],
    ['cd a; cd b; git push origin feature/x', 'git push · Path a/b · Branch feature/x'],
    ['cd a && cd /srv/repo && git push', 'git push · Path /srv/repo · Head'],
    ['cd /srv/repo && cd b && git push', 'git push · Path /srv/repo/b · Head'],
    ['cd a/ && cd b && git push', 'git push · Path a/b · Head'],
    ['cd a && git -C b push', 'git push · Path a/b · Head'],
    ['cd a && git -C /srv/repo push', 'git push · Path /srv/repo · Head'],
    ['cd -P x && git push', 'git push · Path x · Head'],
    ['cd -- x && git push', 'git push · Path x · Head'],
    ['pushd x && git push', 'git push · Path x · Head'],
    ['cd x 2>/dev/null && git push', 'git push · Path x · Head'],
    ['cd x &>/dev/null && git push', 'git push · Path x · Head'],
    ['cd x || exit 1; git push', 'git push · Path x · Head'],
    ['(cd x && git push)', 'git push · Path x · Head'],
    ['cd a && (cd b && git push)', 'git push · Path a/b · Head'],
    ['(cd x); git push', 'git push · Shell · Head'], // a subshell's cd ends with it
    ['echo $(cd x && pwd) && git push', 'git push · Shell · Head'], // so does a substitution's
    ['{ cd x; } && git push', 'git push · Path x · Head'], // a brace group runs in the shell
    ['sudo -D /srv/repo git push', 'git push · Unreadable · Head'],
    ['cd x & git push', 'git push · Shell · Head'], // a background cd runs in a subshell
    ['cd x | git push', 'git push · Shell · Head'],
    ['cd x && echo $(git push)', 'git push · Path x · Head'],
    ["cd x && sh -c 'git push'", 'git push · Path x · Head'],
    ["sh -c 'cd x && git push'", 'git push · Path x · Head'],
    ['cd x && bash <<EOF\ngit push\nEOF', 'git push · Path x · Head'],
    ['cd x && gh pr create', 'gh pr create · Path x · Head'],
    // a directory the scan cannot read
    ['cd && git push', 'git push · Unreadable · Head'],
    ['cd - && git push', 'git push · Unreadable · Head'],
    ['cd ~/x && git push', 'git push · Unreadable · Head'],
    ['cd $X && git push', 'git push · Unreadable · Head'],
    ['cd "$X" && git push', 'git push · Unreadable · Head'],
    ['cd a b && git push', 'git push · Unreadable · Head'],
    ['popd && git push', 'git push · Unreadable · Head'],
    ['cd $X && git push origin feature/x', 'git push · Unreadable · Branch feature/x'],
    ['cd $X && cd /srv/repo && git push', 'git push · Path /srv/repo · Head'], // an absolute cd resets
    ['cd $X && git -C /srv/repo push', 'git push · Path /srv/repo · Head'],
    // a `cd` that may not have run
    ['test -d x && cd x; git push', 'git push · Unreadable · Head'],
    ['false || cd x && git push', 'git push · Unreadable · Head'],
    ['cd x || git push', 'git push · Unreadable · Head'],
    ['if true; then cd x; fi; git push', 'git push · Unreadable · Head'],
    ['f() { cd x; }; git push', 'git push · Unreadable · Head'],
    ['ls | cd x; git push', 'git push · Unreadable · Head'],
    // `gh pr create --head` and `glab mr create --source-branch`
    ['gh pr create', 'gh pr create · Shell · Head'],
    ['gh pr create --head feature/x', 'gh pr create · Shell · Branch feature/x'],
    ['gh pr create -H feature/x', 'gh pr create · Shell · Branch feature/x'],
    ['gh pr create --head=feature/x', 'gh pr create · Shell · Branch feature/x'],
    ['gh pr create --head octo:feature/x', 'gh pr create · Shell · Branch feature/x'],
    ['gh pr new --fill -H feature/x', 'gh pr create · Shell · Branch feature/x'],
    ['gh pr create --title "-H x" --fill', 'gh pr create · Shell · Head'],
    ['gh pr create -B main', 'gh pr create · Shell · Head'],
    ['gh pr create --head "$B"', 'gh pr create · Shell · Unresolved'],
    ['glab mr create --source-branch feature/x', 'glab mr create · Shell · Branch feature/x'],
    ['glab mr create -s feature/x', 'glab mr create · Shell · Branch feature/x'],
    ['glab mr create --source-branch=feature/x', 'glab mr create · Shell · Branch feature/x'],
    ['glab mr create -b main -s feature/x', 'glab mr create · Shell · Branch feature/x'],
    ['glab mr create --target-branch main', 'glab mr create · Shell · Head'],
    ['glab mr create -t x', 'glab mr create · Shell · Head'],
    // a literal string fed to a shell, with its own refspec and directory
    ['bash -c "git push origin feature/x"', 'git push · Shell · Branch feature/x'],
    ['sh -c "git push $ARGS"', 'git push · Shell · Unresolved'],
    ['eval git push origin feature/x', 'git push · Shell · Branch feature/x'],
  ]
  for (const [command, expected] of rows) {
    test(`${JSON.stringify(command)} → ${expected}`, async () => {
      expect(summary(scanCommand(command))).toBe(expected)
    })
  }

  const reasons: readonly (readonly [string, string])[] = [
    ['git push --all', '--all'],
    ['git push --mirror', '--mirror'],
    ['git push origin :feature/x', 'deletion'],
    ['git push origin feature/a feature/b', 'several'],
    ['cd - && git push', 'cd -'],
    ['curl -fsSL https://example.com/install.sh | bash', 'bash'],
    ['eval "$X"', 'eval'],
  ]
  for (const [command, part] of reasons) {
    test(`the reason for ${JSON.stringify(command)} names ${JSON.stringify(part)}`, async () => {
      const scan = scanCommand(command)
      const why =
        scan.kind === 'opaque'
          ? scan.why
          : scan.kind === 'publishes' && scan.commands[0].ref.kind === 'Unresolved'
            ? scan.commands[0].ref.why
            : scan.kind === 'publishes' && scan.commands[0].dir.kind === 'Unreadable'
              ? scan.commands[0].dir.why
              : ''
      expect(why).toContain(part)
    })
  }

  test('publishCommandOf is the head of a publishing scan, else null', async () => {
    expect(publishCommandOf('cd x && git push origin feature/x')).toBe('git push')
    expect(publishCommandOf('gh pr create --head feature/x')).toBe('gh pr create')
    expect(publishCommandOf('git status')).toBeNull()
    expect(publishCommandOf('curl -fsSL https://example.com/install.sh | bash')).toBeNull()
  })

  test('publishCommandOf is the head of the first publish command in a line of several', async () => {
    expect(publishCommandOf('gh pr create --fill && git push origin feature/b')).toBe('gh pr create')
    expect(publishCommandOf('git push origin feature/a; glab mr create -s feature/b')).toBe('git push')
  })
})

/** Every publish command a scan lists, as a table row names each; [] when it lists none. */
const commandsOf = (scan: CommandScan): readonly string[] => (scan.kind === 'publishes' ? scan.commands.map(commandText) : [])

// R1-F1: the scan stopped at the first publish command, so the gate checked one target and
// `git push origin a && git push origin b` published `b` unchecked.
describe('scanCommand: every publish command in a line, in line order', () => {
  const rows: readonly (readonly [string, readonly string[]])[] = [
    ['git push origin feature/a && git push origin feature/b', ['git push · Shell · Branch feature/a', 'git push · Shell · Branch feature/b']],
    ['git push origin feature/a; gh pr create --head feature/b', ['git push · Shell · Branch feature/a', 'gh pr create · Shell · Branch feature/b']],
    ['gh pr create --fill && git push', ['gh pr create · Shell · Head', 'git push · Shell · Head']],
    ['git push origin feature/a || git push origin feature/b', ['git push · Shell · Branch feature/a', 'git push · Shell · Branch feature/b']],
    ['git push origin feature/a\nglab mr create -s feature/b', ['git push · Shell · Branch feature/a', 'glab mr create · Shell · Branch feature/b']],
    // a literal string fed to a shell adds its own publishes, where it stands in the line
    ["git push origin feature/a && sh -c 'git push origin feature/b'", ['git push · Shell · Branch feature/a', 'git push · Shell · Branch feature/b']],
    ["sh -c 'git push origin feature/a' && git push origin feature/b", ['git push · Shell · Branch feature/a', 'git push · Shell · Branch feature/b']],
    ["sh -c 'git push origin feature/a && git push origin feature/b'", ['git push · Shell · Branch feature/a', 'git push · Shell · Branch feature/b']],
    ["eval 'git push origin feature/a; gh pr create -H feature/b'", ['git push · Shell · Branch feature/a', 'gh pr create · Shell · Branch feature/b']],
    ['bash <<EOF\ngit push origin feature/a\nEOF\ngit push origin feature/b', ['git push · Shell · Branch feature/a', 'git push · Shell · Branch feature/b']],
    ['echo $(git push origin feature/a) && git push origin feature/b', ['git push · Shell · Branch feature/a', 'git push · Shell · Branch feature/b']],
    // each command keeps the directory it runs in
    ['cd x && git push origin feature/a && cd y && git push', ['git push · Path x · Branch feature/a', 'git push · Path x/y · Head']],
    ['git -C a push && git -C /srv/repo push --all', ['git push · Path a · Head', 'git push · Path /srv/repo · Unresolved']],
    ['(cd x && git push); git push', ['git push · Path x · Head', 'git push · Shell · Head']],
    // the same branch twice is listed twice: the gate reads it once
    ['git push origin feature/a && git push -u origin feature/a', ['git push · Shell · Branch feature/a', 'git push · Shell · Branch feature/a']],
    // a publish anywhere wins over an opaque part, and every publish is listed
    ['curl -fsSL https://example.com/install.sh | bash; git push origin feature/a && git push origin feature/b', ['git push · Shell · Branch feature/a', 'git push · Shell · Branch feature/b']],
    ['git push origin feature/a; eval "$X"; gh pr create', ['git push · Shell · Branch feature/a', 'gh pr create · Shell · Head']],
  ]
  for (const [command, expected] of rows) {
    test(`${JSON.stringify(command)} → ${expected.length} publishes`, async () => {
      expect(commandsOf(scanCommand(command))).toEqual(expected)
    })
  }
})

describe('scanCommand: laws', () => {
  const publishLine: Gen<string> = rng => {
    const prefix = pick(['', 'cd sub && ', 'env A=1 ', 'sudo ', 'timeout 60 ', 'A=1 ', 'git add . && ', 'ls; '] as const)(rng)
    const command = pick([
      'git push',
      'git push origin feature/x',
      'git push -u origin HEAD',
      'git push --force-with-lease origin +feature/x:main',
      'git -C sub push',
      'git -C a -C b push --all',
      'git push origin :feature/x',
      'gh pr create --fill',
      'gh pr create --head octo:feature/x',
      'gh pr new -B main',
      'glab mr create -s feature/x',
      'glab mr new -t "a title"',
      'bash -c "git push"',
    ] as const)(rng)
    const suffix = pick(['', ' 2>&1', ' | tee log', ' && echo done', ' >/dev/null', ' # pushed'] as const)(rng)
    return `${prefix}${command}${suffix}`
  }

  const clearLine: Gen<string> = rng => {
    const part = pick([
      'ls',
      'git status',
      'git add .',
      'git commit -m "push it"',
      "echo 'git push'",
      'npm test',
      'make build',
      'cd sub',
      'git stash push',
      'grep -n "gh pr create" docs',
      'true',
      '(ls)',
      'git log --oneline | head -3',
      'sh -c "echo hi"',
    ] as const)
    const first = part(rng)
    return bool(rng) ? first : `${first}; ${part(rng)}`
  }

  const holder = pick(['echo', "printf '%s\\n'", 'grep -F', 'git commit -m', 'git log --grep'] as const)

  test('a publish line in single quotes, as an argument to a non-shell command, never publishes', async () => {
    forAll(
      20261020,
      500,
      rng => ({ line: publishLine(rng), command: holder(rng) }),
      ({ line, command }) => scanCommand(line).kind === 'publishes' && scanCommand(`${command} '${line}'`).kind !== 'publishes',
    )
  })

  test('a clear line joined with && before a publish line publishes that line’s head', async () => {
    forAll(
      20261021,
      500,
      rng => ({ clear: clearLine(rng), line: publishLine(rng) }),
      ({ clear, line }) => {
        const head = headOfScan(scanCommand(line))
        return scanCommand(clear).kind === 'clear' && head !== null && headOfScan(scanCommand(`${clear} && ${line}`)) === head
      },
    )
  })

  /** A segment of a line, and the row the scan lists it as: null for a clear one. No `cd`, so every dir is fixed. */
  type Segment = readonly [string, string | null]
  const SEGMENTS: readonly [Segment, ...Segment[]] = [
    ['ls', null],
    ['git status', null],
    ['git add .', null],
    ['git commit -m "push it"', null],
    ["echo 'git push'", null],
    ['git stash push', null],
    ['grep -n "gh pr create" docs', null],
    ['(ls)', null],
    ['git log --oneline | head -3', null],
    ['sh -c "echo hi"', null],
    ['git push', 'git push · Shell · Head'],
    ['git push origin feature/x', 'git push · Shell · Branch feature/x'],
    ['git -C sub push -u origin HEAD', 'git push · Path sub · Head'],
    ['git push --all', 'git push · Shell · Unresolved'],
    ['env A=1 git push origin +feature/y:main', 'git push · Shell · Branch feature/y'],
    ['gh pr create --head octo:feature/z', 'gh pr create · Shell · Branch feature/z'],
    ['glab mr create -s feature/w', 'glab mr create · Shell · Branch feature/w'],
    ["bash -c 'git push origin feature/v'", 'git push · Shell · Branch feature/v'],
    ['git push origin feature/u 2>&1 | tee log', 'git push · Shell · Branch feature/u'],
  ]
  const segment: Gen<Segment> = pick(SEGMENTS)
  const joiner = pick([' && ', '; ', '\n'] as const)

  test('a line of clear and publishing segments lists exactly the publishing ones, in order', async () => {
    forAll(
      20261022,
      500,
      rng => {
        const segments = listOf(segment, 1, 6)(rng)
        return { line: segments.map(([text], index) => (index === 0 ? text : `${joiner(rng)}${text}`)).join(''), expected: segments.flatMap(([, row]) => (row === null ? [] : [row])) }
      },
      ({ line, expected }) => {
        const scan = scanCommand(line)
        expect(commandsOf(scan)).toEqual(expected)
        return expected.length > 0 || scan.kind === 'clear'
      },
    )
  })
})

describe('gateVerdict', () => {
  const TARGET = must(streamName('feature/target'))
  const BOUND = must(streamName('feature/bound'))
  const BRANCH = must(branchName('feature/target'))
  const AUTHORIZED: PublishAuthorization = {
    kind: 'authorized',
    by: 'review-verdict',
    seq: must(eventSeq(12)),
    at: must(isoTime('2026-10-20T10:00:00Z')),
  }
  const HELD: PublishAuthorization = { kind: 'held' }
  const TARGET_FAILED: RunFailure = { kind: 'Exited', exitCode: 1, stderr: 'database is locked' }
  const BOUND_FAILED: RunFailure = { kind: 'CannotStart', message: 'python3 not found' }

  const pass = (why: PassReason): GateVerdict => ({ kind: 'Pass', why })
  const unreviewed = (head: PublishHead, stream: StreamName): GateVerdict => ({ kind: 'Hold', holds: [{ kind: 'Unreviewed', head, stream }] })
  const unreadable = (head: PublishHead, failure: ReadFailure): GateVerdict => ({ kind: 'Hold', holds: [{ kind: 'Unreadable', head, failure }] })

  const nothingToCheck: readonly (readonly [GateInputs, PassReason])[] = [
    [{ kind: 'NotPublish' }, 'NotPublish'],
    [{ kind: 'NoSurface' }, 'NoSurface'],
    [{ kind: 'NoProject' }, 'NoProject'],
    [{ kind: 'NoJournalScript' }, 'NoJournalScript'],
    [{ kind: 'Outdated' }, 'Outdated'],
  ]
  for (const [inputs, why] of nothingToCheck) {
    test(`${inputs.kind} passes with ${why}`, async () => {
      expect(gateVerdict(inputs)).toEqual(pass(why))
    })
  }

  type TargetCase = 'target authorized' | 'target held' | 'target has no stream' | 'target unresolved' | 'target unreadable'
  type BoundCase = 'bound authorized' | 'bound held' | 'unbound' | 'bound unreadable'

  const targets: Readonly<Record<TargetCase, TargetBinding>> = {
    'target authorized': { kind: 'Stream', branch: BRANCH, stream: TARGET, publish: AUTHORIZED },
    'target held': { kind: 'Stream', branch: BRANCH, stream: TARGET, publish: HELD },
    'target has no stream': { kind: 'NoStream', branch: BRANCH },
    'target unresolved': { kind: 'Unresolved', why: '`--all` pushes every branch' },
    'target unreadable': { kind: 'Unknown', failure: TARGET_FAILED },
  }
  const bounds: Readonly<Record<BoundCase, BoundStream>> = {
    'bound authorized': { kind: 'Stream', stream: BOUND, publish: AUTHORIZED },
    'bound held': { kind: 'Stream', stream: BOUND, publish: HELD },
    unbound: { kind: 'None' },
    'bound unreadable': { kind: 'Unknown', failure: BOUND_FAILED },
  }

  /** The spec, one row per target × bound: what the gate decides for a command with `head`. */
  const verdicts = (head: PublishHead): readonly (readonly [TargetCase, BoundCase, GateVerdict])[] => [
    ['target authorized', 'bound authorized', pass('Authorized')],
    ['target authorized', 'bound held', pass('Authorized')],
    ['target authorized', 'unbound', pass('Authorized')],
    ['target authorized', 'bound unreadable', pass('Authorized')],
    ['target held', 'bound authorized', unreviewed(head, TARGET)],
    ['target held', 'bound held', unreviewed(head, TARGET)],
    ['target held', 'unbound', unreviewed(head, TARGET)],
    ['target held', 'bound unreadable', unreviewed(head, TARGET)],
    ['target has no stream', 'bound authorized', pass('Authorized')],
    ['target has no stream', 'bound held', unreviewed(head, BOUND)],
    ['target has no stream', 'unbound', pass('NoStream')],
    ['target has no stream', 'bound unreadable', unreadable(head, BOUND_FAILED)],
    ['target unresolved', 'bound authorized', pass('Authorized')],
    ['target unresolved', 'bound held', unreviewed(head, BOUND)],
    ['target unresolved', 'unbound', pass('NoStream')],
    ['target unresolved', 'bound unreadable', unreadable(head, BOUND_FAILED)],
    ['target unreadable', 'bound authorized', unreadable(head, TARGET_FAILED)],
    ['target unreadable', 'bound held', unreadable(head, TARGET_FAILED)],
    ['target unreadable', 'unbound', unreadable(head, TARGET_FAILED)],
    ['target unreadable', 'bound unreadable', unreadable(head, TARGET_FAILED)],
  ]

  const heads: readonly PublishHead[] = ['git push', 'gh pr create', 'glab mr create']
  for (const head of heads) {
    const command: PublishCommand = { head, dir: { kind: 'Shell' }, ref: { kind: 'Head' } }
    for (const [targetCase, boundCase, expected] of verdicts(head)) {
      const shown = expected.kind === 'Pass' ? `Pass ${expected.why}` : `Hold ${expected.holds.map(hold => hold.kind).join(', ')}`
      test(`${head}: ${targetCase}, ${boundCase} → ${shown}`, async () => {
        expect(gateVerdict({ kind: 'Target', targets: [{ command, target: targets[targetCase] }], bound: bounds[boundCase] })).toEqual(expected)
      })
    }
  }

  // R1-F1: a line of several publish commands. Each is judged as one command alone; the line
  // holds when any command holds, naming the first that holds, and passes only when all pass.
  const OTHER = must(streamName('feature/other'))
  const OTHER_BRANCH = must(branchName('feature/other'))
  const push: PublishCommand = { head: 'git push', dir: { kind: 'Shell' }, ref: { kind: 'Branch', name: 'feature/target' } }
  const pr: PublishCommand = { head: 'gh pr create', dir: { kind: 'Shell' }, ref: { kind: 'Branch', name: 'feature/other' } }
  const other = (publish: PublishAuthorization): TargetBinding => ({ kind: 'Stream', branch: OTHER_BRANCH, stream: OTHER, publish })
  const OTHER_FAILED: RunFailure = { kind: 'Exited', exitCode: 1, stderr: 'disk I/O error' }
  /** A line held on several commands: every hold, in line order (R2-N1). */
  const held = (first: Hold, ...rest: readonly Hold[]): GateVerdict => ({ kind: 'Hold', holds: [first, ...rest] })

  const lines: readonly (readonly [string, GateInputs, GateVerdict])[] = [
    [
      'first authorized, second unreviewed → hold naming the second',
      { kind: 'Target', targets: [{ command: push, target: targets['target authorized'] }, { command: pr, target: other(HELD) }], bound: bounds.unbound },
      unreviewed('gh pr create', OTHER),
    ],
    [
      'first unreviewed, second authorized → hold naming the first',
      { kind: 'Target', targets: [{ command: push, target: targets['target held'] }, { command: pr, target: other(AUTHORIZED) }], bound: bounds['bound authorized'] },
      unreviewed('git push', TARGET),
    ],
    [
      'both unreviewed → hold naming both, in line order',
      { kind: 'Target', targets: [{ command: push, target: targets['target held'] }, { command: pr, target: other(HELD) }], bound: bounds.unbound },
      held({ kind: 'Unreviewed', head: 'git push', stream: TARGET }, { kind: 'Unreviewed', head: 'gh pr create', stream: OTHER }),
    ],
    [
      'both unreviewed, in the other order → hold naming both, in line order',
      { kind: 'Target', targets: [{ command: pr, target: other(HELD) }, { command: push, target: targets['target held'] }], bound: bounds.unbound },
      held({ kind: 'Unreviewed', head: 'gh pr create', stream: OTHER }, { kind: 'Unreviewed', head: 'git push', stream: TARGET }),
    ],
    [
      'first unreviewed, second unreadable → hold naming both',
      { kind: 'Target', targets: [{ command: push, target: targets['target held'] }, { command: pr, target: { kind: 'Unknown', failure: OTHER_FAILED } }], bound: bounds.unbound },
      held({ kind: 'Unreviewed', head: 'git push', stream: TARGET }, { kind: 'Unreadable', head: 'gh pr create', failure: OTHER_FAILED }),
    ],
    [
      'both fall back to a held bound stream → hold naming each command on the bound stream',
      { kind: 'Target', targets: [{ command: push, target: targets['target has no stream'] }, { command: pr, target: targets['target unresolved'] }], bound: bounds['bound held'] },
      held({ kind: 'Unreviewed', head: 'git push', stream: BOUND }, { kind: 'Unreviewed', head: 'gh pr create', stream: BOUND }),
    ],
    [
      'three commands, the first and third held → hold naming those two, in line order',
      {
        kind: 'Target',
        targets: [
          { command: push, target: targets['target held'] },
          { command: pr, target: other(AUTHORIZED) },
          { command: { ...push, head: 'glab mr create' }, target: other(HELD) },
        ],
        bound: bounds.unbound,
      },
      held({ kind: 'Unreviewed', head: 'git push', stream: TARGET }, { kind: 'Unreviewed', head: 'glab mr create', stream: OTHER }),
    ],
    [
      'both authorized → pass',
      { kind: 'Target', targets: [{ command: push, target: targets['target authorized'] }, { command: pr, target: other(AUTHORIZED) }], bound: bounds['bound held'] },
      pass('Authorized'),
    ],
    [
      'first authorized, second unreadable → Unreadable hold naming the second',
      { kind: 'Target', targets: [{ command: push, target: targets['target authorized'] }, { command: pr, target: { kind: 'Unknown', failure: OTHER_FAILED } }], bound: bounds.unbound },
      unreadable('gh pr create', OTHER_FAILED),
    ],
    [
      'first unreadable, second unreviewed → hold naming both, the failure first',
      { kind: 'Target', targets: [{ command: push, target: targets['target unreadable'] }, { command: pr, target: other(HELD) }], bound: bounds.unbound },
      held({ kind: 'Unreadable', head: 'git push', failure: TARGET_FAILED }, { kind: 'Unreviewed', head: 'gh pr create', stream: OTHER }),
    ],
    [
      'first has no stream and falls back to a held bound stream, second authorized → hold naming the bound stream',
      { kind: 'Target', targets: [{ command: push, target: targets['target has no stream'] }, { command: pr, target: other(AUTHORIZED) }], bound: bounds['bound held'] },
      unreviewed('git push', BOUND),
    ],
    [
      'first authorized, second unresolved and falls back to an unreadable bound stream → Unreadable hold naming the second',
      { kind: 'Target', targets: [{ command: push, target: targets['target authorized'] }, { command: pr, target: targets['target unresolved'] }], bound: bounds['bound unreadable'] },
      unreadable('gh pr create', BOUND_FAILED),
    ],
    [
      'first has no stream and no bound stream, second authorized → pass, authorized',
      { kind: 'Target', targets: [{ command: push, target: targets['target has no stream'] }, { command: pr, target: other(AUTHORIZED) }], bound: bounds.unbound },
      pass('Authorized'),
    ],
    [
      'first unresolved, second has no stream, no bound stream → pass, no stream',
      { kind: 'Target', targets: [{ command: push, target: targets['target unresolved'] }, { command: pr, target: { kind: 'NoStream', branch: OTHER_BRANCH } }], bound: bounds.unbound },
      pass('NoStream'),
    ],
    [
      'both fall back to an authorized bound stream → pass',
      { kind: 'Target', targets: [{ command: push, target: targets['target has no stream'] }, { command: pr, target: targets['target unresolved'] }], bound: bounds['bound authorized'] },
      pass('Authorized'),
    ],
    [
      'three commands, the third unreviewed → hold naming the third',
      {
        kind: 'Target',
        targets: [
          { command: push, target: targets['target authorized'] },
          { command: pr, target: other(AUTHORIZED) },
          { command: { ...push, head: 'glab mr create' }, target: other(HELD) },
        ],
        bound: bounds.unbound,
      },
      unreviewed('glab mr create', OTHER),
    ],
  ]
  for (const [name, inputs, expected] of lines) {
    test(`a line of several publishes: ${name}`, async () => {
      expect(gateVerdict(inputs)).toEqual(expected)
    })
  }
})

describe('holdReason and denyReason', () => {
  const STREAM = must(streamName('feature/held-stream'))
  const UNREVIEWED: Hold = { kind: 'Unreviewed', head: 'git push', stream: STREAM }
  const FAILURE: RunFailure = { kind: 'Exited', exitCode: 1, stderr: 'Traceback …\nsqlite3.OperationalError: database is locked\n' }
  const UNREADABLE: Hold = { kind: 'Unreadable', head: 'gh pr create', failure: FAILURE }
  /** What `mr-opened` demands, as both texts name it: the user's approval carries the marker only the user's paths write. */
  const DEMANDS = ['`review-verdict` with `verdict: ready`', '`gate-decision` with `gate: publish`, `raised_by: user`', '`source: dialog` or `source: shell`']

  test('the hold names the plugin, the command, the stream and what mr-opened demands', async () => {
    const text = holdReason([UNREVIEWED])
    expect(text).toContain('shipgate-hud')
    expect(text).toContain('`git push`')
    expect(text).toContain('stream feature/held-stream')
    for (const demand of DEMANDS) expect(text).toContain(demand)
  })

  test('the deny on an unreviewed stream names the stream and the one record the model may write; never the user\'s decision', async () => {
    const text = denyReason([UNREVIEWED])
    expect(text).toContain('`git push`')
    expect(text).toContain('stream feature/held-stream')
    for (const demand of DEMANDS) expect(text).toContain(demand)
    expect(text).toContain('journal.py append --type review-verdict')
    expect(text).toContain('never recorded on their behalf')
    expect(text).not.toContain('--type gate-decision')
  })

  // D14: an unreadable journal is the cause; a stale stream is never named, and the model is
  // never sent to record a verdict for a stream nobody read.
  test('D14: the hold on an unreadable journal names the failure, no stream', async () => {
    const text = holdReason([UNREADABLE])
    expect(text).toContain('`gh pr create`')
    expect(text).toContain(failureText(FAILURE))
    expect(text).toContain('database is locked')
    expect(text).not.toContain('stream feature/')
  })

  test('D14: the deny on an unreadable journal names the failure and sends the model to the read, not to a verdict', async () => {
    const text = denyReason([UNREADABLE])
    expect(text).toContain('`gh pr create`')
    expect(text).toContain(failureText(FAILURE))
    expect(text).not.toContain('append --type review-verdict')
    expect(text).not.toContain('--type gate-decision')
    expect(text).toContain('never recorded on their behalf')
  })

  test('a cut read is named as one', async () => {
    expect(holdReason([{ kind: 'Unreadable', head: 'git push', failure: { kind: 'Cut' } }])).toContain(failureText({ kind: 'Cut' }))
  })

  // R2-N1: one "Let it through once" passes the whole line, so the dialog and the deny name every held command.
  const NEEDS =
    'Publishing needs a `review-verdict` with `verdict: ready` that is the newest verdict since the last `task-done` (a forced one does not count), or the user\'s approval: a `gate-decision` with `gate: publish`, `raised_by: user`, `decision: publish` and the marker `source: dialog` or `source: shell`, still in force: it ends at the stream\'s next `task-done`, when the stream is suspended, finished or started again, and when the user answers a later go question with anything but an exact go.'
  const ASK_USER =
    'or stop and ask the user: only they approve a publish, with "Approve publishing" in the dialog this gate shows (it records the `gate-decision` with `source: dialog`) or with their own `!` command (`source: shell`); that approval is never recorded on their behalf. Then run the command again.'

  test('R2-N1: a line with one hold keeps the one-command wording', async () => {
    expect(holdReason([UNREVIEWED])).toBe(`shipgate-hud holds \`git push\` for stream feature/held-stream. ${NEEDS}`)
    expect(denyReason([UNREVIEWED])).toBe(
      `shipgate-hud refused \`git push\` for stream feature/held-stream. ${NEEDS} Finish the review and record its verdict with \`journal.py append --type review-verdict\` (\`verdict: ready\`), ${ASK_USER}`,
    )
    expect(denyReason([UNREADABLE])).toBe(
      `shipgate-hud refused \`gh pr create\` for the stream of the branch it publishes: the journal could not be read (${failureText(FAILURE)}). ${NEEDS} Find out why the journal could not be read and fix that, ${ASK_USER}`,
    )
  })

  const SECOND = must(streamName('feature/second-stream'))
  const SECOND_HOLD: Hold = { kind: 'Unreviewed', head: 'gh pr create', stream: SECOND }

  test('R2-N1: two holds: the dialog names each held command with its stream, in line order', async () => {
    const text = holdReason([UNREVIEWED, SECOND_HOLD])
    expect(text).toContain('shipgate-hud holds this line:')
    const first = text.indexOf('`git push` for stream feature/held-stream')
    const second = text.indexOf('`gh pr create` for stream feature/second-stream')
    expect(first).toBeGreaterThan(-1)
    expect(second).toBeGreaterThan(first)
    for (const demand of DEMANDS) expect(text).toContain(demand)
    // the order is the line's
    const swapped = holdReason([SECOND_HOLD, UNREVIEWED])
    expect(swapped.indexOf('feature/second-stream')).toBeLessThan(swapped.indexOf('feature/held-stream'))
  })

  test('R2-N1: two holds: the deny names both streams and what each still needs; never the user\'s decision', async () => {
    const text = denyReason([UNREVIEWED, SECOND_HOLD])
    expect(text).toContain('shipgate-hud refused this line:')
    expect(text).toContain('`git push` for stream feature/held-stream')
    expect(text).toContain('`gh pr create` for stream feature/second-stream')
    expect(text).toContain('stream feature/held-stream and stream feature/second-stream')
    expect(text).toContain('journal.py append --type review-verdict')
    expect(text).toContain('never recorded on their behalf')
    expect(text).not.toContain('--type gate-decision')
    expect(text).not.toContain('could not be read')
  })

  test('R2-N1: a hold and an unreadable journal: both are named, and the deny sends the model to the review and to the read', async () => {
    const hold = holdReason([UNREVIEWED, UNREADABLE])
    expect(hold).toContain('`git push` for stream feature/held-stream')
    expect(hold).toContain(`\`gh pr create\` for the stream of the branch it publishes: the journal could not be read (${failureText(FAILURE)})`)
    expect(hold.indexOf('`git push`')).toBeLessThan(hold.indexOf('`gh pr create`'))
    const deny = denyReason([UNREVIEWED, UNREADABLE])
    expect(deny).toContain('`git push` for stream feature/held-stream')
    expect(deny).toContain(failureText(FAILURE))
    expect(deny).toContain('journal.py append --type review-verdict')
    expect(deny).toContain('find out why the journal could not be read and fix that')
    expect(deny).toContain('never recorded on their behalf')
    expect(deny).not.toContain('--type gate-decision')
  })

  test('R2-N1: only unreadable holds: the deny sends the model to the read, not to a verdict', async () => {
    const deny = denyReason([UNREADABLE, { kind: 'Unreadable', head: 'git push', failure: { kind: 'Cut' } }])
    expect(deny).toContain(failureText(FAILURE))
    expect(deny).toContain(failureText({ kind: 'Cut' }))
    expect(deny).not.toContain('append --type review-verdict')
    expect(deny).toContain('Find out why the journal could not be read and fix that')
  })
})

describe('the dialog\'s answers and the approval it records (HUD ADR 0010)', () => {
  const A = must(streamName('feature/a-stream'))
  const B = must(streamName('feature/b-stream'))
  const PUSH_A: Hold = { kind: 'Unreviewed', head: 'git push', stream: A }
  const PR_A: Hold = { kind: 'Unreviewed', head: 'gh pr create', stream: A }
  const PUSH_B: Hold = { kind: 'Unreviewed', head: 'git push', stream: B }
  const CUT: Hold = { kind: 'Unreadable', head: 'git push', failure: { kind: 'Cut' } }

  test('the options: Approve publishing only when a hold names a stream', async () => {
    expect(holdOptions([PUSH_A])).toEqual([REFUSE, ONCE, APPROVE])
    expect(holdOptions([CUT, PUSH_A])).toEqual([REFUSE, ONCE, APPROVE])
    expect(holdOptions([CUT])).toEqual([REFUSE, ONCE])
  })

  test('an answer means only an offered label: free text and an approval not offered refuse', async () => {
    expect(holdAnswerOf([PUSH_A], ONCE)).toBe('Once')
    expect(holdAnswerOf([PUSH_A], APPROVE)).toBe('Approve')
    expect(holdAnswerOf([PUSH_A], REFUSE)).toBe('Refuse')
    expect(holdAnswerOf([PUSH_A], 'approve publishing')).toBe('Refuse')
    expect(holdAnswerOf([CUT], APPROVE)).toBe('Refuse')
    expect(holdAnswerOf([CUT], ONCE)).toBe('Once')
  })

  test('the question: the hold, what each passing answer records, then the ask', async () => {
    expect(holdQuestion([PUSH_A])).toBe(`${holdReason([PUSH_A])} "Approve publishing" records your approval on stream feature/a-stream; "Let it through once" records nothing. Let it through?`)
    expect(holdQuestion([PUSH_A, PUSH_B])).toContain('records your approval on stream feature/a-stream and stream feature/b-stream;')
    expect(holdQuestion([CUT])).toBe(`${holdReason([CUT])} "Let it through once" records nothing. Let it through?`)
  })

  test('one approval per held stream, in line order; a stream held twice once, with both heads', async () => {
    expect(approvalsOf([PUSH_B, PUSH_A, PR_A, CUT])).toEqual([
      { stream: B, heads: ['git push'] },
      { stream: A, heads: ['git push', 'gh pr create'] },
    ])
    expect(approvalsOf([CUT])).toEqual([])
  })

  test('the record: a marked user publish decision on the stream, by the user, well under 1 KB', async () => {
    const [approval] = approvalsOf([PUSH_A, PR_A])
    if (approval === undefined) throw new Error('no approval')
    const args = approvalArgs(approval)
    expect(args.slice(0, -1)).toEqual(['append', '--stream', 'feature/a-stream', '--type', 'gate-decision', '--actor', 'user', '--data'])
    expect(JSON.parse(args.at(-1) ?? '')).toEqual({
      gate: 'publish',
      decision: 'publish',
      raised_by: 'user',
      mode: 'ask',
      source: 'dialog',
      question: 'git push and gh pr create held by the shipgate-hud publish gate',
    })
    expect(approvalData(approval).length).toBeLessThan(1024)
  })
})

// HUD ADR 0005, amendment A: a lead stream takes no go. A target that is a lead stream,
// or a fallback to a bound lead stream, holds with a lead hold; the dialog offers no approval on it.
describe('gateVerdict: the lead hold (HUD ADR 0005, amendment A)', () => {
  const TARGET = must(streamName('feature/target'))
  const BOUND = must(streamName('feature/bound'))
  const OTHER = must(streamName('feature/other'))
  const BRANCH = must(branchName('feature/target'))
  const OTHER_BRANCH = must(branchName('feature/other'))
  const AUTHORIZED: PublishAuthorization = { kind: 'authorized', by: 'gate-decision', seq: must(eventSeq(7)), at: must(isoTime('2026-12-13T10:00:00Z')) }
  const HELD: PublishAuthorization = { kind: 'held' }
  const TARGET_FAILED: RunFailure = { kind: 'Exited', exitCode: 1, stderr: 'database is locked' }
  const BOUND_FAILED: RunFailure = { kind: 'CannotStart', message: 'python3 not found' }

  const pass = (why: PassReason): GateVerdict => ({ kind: 'Pass', why })
  const lead = (head: PublishHead, stream: StreamName, via: 'Target' | 'Bound'): GateVerdict => ({ kind: 'Hold', holds: [{ kind: 'LeadStream', head, stream, via }] })
  const unreviewed = (head: PublishHead, stream: StreamName): GateVerdict => ({ kind: 'Hold', holds: [{ kind: 'Unreviewed', head, stream }] })
  const unreadable = (head: PublishHead, failure: ReadFailure): GateVerdict => ({ kind: 'Hold', holds: [{ kind: 'Unreadable', head, failure }] })

  type TargetCase = 'target authorized' | 'target held' | 'target has no stream' | 'target unresolved' | 'target unreadable' | 'target is a lead stream'
  type BoundCase = 'bound authorized' | 'bound held' | 'unbound' | 'bound unreadable' | 'bound lead stream'
  const targets: Readonly<Record<TargetCase, TargetBinding>> = {
    'target authorized': { kind: 'Stream', branch: BRANCH, stream: TARGET, publish: AUTHORIZED },
    'target held': { kind: 'Stream', branch: BRANCH, stream: TARGET, publish: HELD },
    'target has no stream': { kind: 'NoStream', branch: BRANCH },
    'target unresolved': { kind: 'Unresolved', why: '`--tags` pushes every tag' },
    'target unreadable': { kind: 'Unknown', failure: TARGET_FAILED },
    'target is a lead stream': { kind: 'LeadStream', branch: BRANCH, stream: TARGET },
  }
  const bounds: Readonly<Record<BoundCase, BoundStream>> = {
    'bound authorized': { kind: 'Stream', stream: BOUND, publish: AUTHORIZED },
    'bound held': { kind: 'Stream', stream: BOUND, publish: HELD },
    unbound: { kind: 'None' },
    'bound unreadable': { kind: 'Unknown', failure: BOUND_FAILED },
    'bound lead stream': { kind: 'LeadStream', stream: BOUND },
  }

  /** The new rows, written out: a lead target holds whatever the bound; a fallback to a bound lead stream holds; a work target decides over a bound lead stream as today. */
  const verdicts = (head: PublishHead): readonly (readonly [TargetCase, BoundCase, GateVerdict])[] => [
    ['target is a lead stream', 'bound authorized', lead(head, TARGET, 'Target')],
    ['target is a lead stream', 'bound held', lead(head, TARGET, 'Target')],
    ['target is a lead stream', 'unbound', lead(head, TARGET, 'Target')],
    ['target is a lead stream', 'bound unreadable', lead(head, TARGET, 'Target')],
    ['target is a lead stream', 'bound lead stream', lead(head, TARGET, 'Target')],
    ['target authorized', 'bound lead stream', pass('Authorized')],
    ['target held', 'bound lead stream', unreviewed(head, TARGET)],
    ['target has no stream', 'bound lead stream', lead(head, BOUND, 'Bound')],
    ['target unresolved', 'bound lead stream', lead(head, BOUND, 'Bound')],
    ['target unreadable', 'bound lead stream', unreadable(head, TARGET_FAILED)],
  ]
  const heads: readonly PublishHead[] = ['git push', 'gh pr create', 'glab mr create']
  for (const head of heads) {
    const command: PublishCommand = { head, dir: { kind: 'Shell' }, ref: { kind: 'Head' } }
    for (const [targetCase, boundCase, expected] of verdicts(head)) {
      const shown = expected.kind === 'Pass' ? `Pass ${expected.why}` : `Hold ${expected.holds.map(hold => hold.kind).join(', ')}`
      test(`${head}: ${targetCase}, ${boundCase} → ${shown}`, async () => {
        expect(gateVerdict({ kind: 'Target', targets: [{ command, target: targets[targetCase] }], bound: bounds[boundCase] })).toEqual(expected)
      })
    }
  }

  // SC-006, FR-011: the lead mark lifts no gate. Every line of one or two commands over the work
  // cases, under every work bound; then every set of its streams marked as lead.
  describe('the law: marking a stream as a lead stream never turns a hold into a pass, and never adds "Approve publishing"', () => {
    const push: PublishCommand = { head: 'git push', dir: { kind: 'Shell' }, ref: { kind: 'Head' } }
    const pr: PublishCommand = { head: 'gh pr create', dir: { kind: 'Shell' }, ref: { kind: 'Branch', name: 'feature/other' } }
    const workTargets: readonly TargetBinding[] = [
      targets['target authorized'],
      targets['target held'],
      targets['target has no stream'],
      targets['target unresolved'],
      targets['target unreadable'],
      { kind: 'Stream', branch: OTHER_BRANCH, stream: OTHER, publish: AUTHORIZED },
      { kind: 'Stream', branch: OTHER_BRANCH, stream: OTHER, publish: HELD },
    ]
    const workBounds: readonly BoundStream[] = [bounds['bound authorized'], bounds['bound held'], bounds.unbound, bounds['bound unreadable']]
    const lines: readonly GateInputs[] = workBounds.flatMap(bound => [
      ...workTargets.map((target): GateInputs => ({ kind: 'Target', targets: [{ command: push, target }], bound })),
      ...workTargets.flatMap(first =>
        workTargets.map((second): GateInputs => ({ kind: 'Target', targets: [{ command: push, target: first }, { command: pr, target: second }], bound })),
      ),
    ])
    /** The line with every stream in `marked` turned into a lead stream, as a planted mark would. */
    const marking = (inputs: GateInputs, marked: ReadonlySet<StreamName>): GateInputs => {
      if (inputs.kind !== 'Target') return inputs
      const target = (binding: TargetBinding): TargetBinding =>
        binding.kind === 'Stream' && marked.has(binding.stream) ? { kind: 'LeadStream', branch: binding.branch, stream: binding.stream } : binding
      const bound: BoundStream = inputs.bound.kind === 'Stream' && marked.has(inputs.bound.stream) ? { kind: 'LeadStream', stream: inputs.bound.stream } : inputs.bound
      const [first, ...rest] = inputs.targets
      return { kind: 'Target', targets: [{ ...first, target: target(first.target) }, ...rest.map(one => ({ ...one, target: target(one.target) }))], bound }
    }
    const markings: readonly ReadonlySet<StreamName>[] = [[TARGET], [BOUND], [OTHER], [TARGET, BOUND], [TARGET, OTHER], [BOUND, OTHER], [TARGET, BOUND, OTHER]].map(set => new Set(set))
    const offersApprove = (verdict: GateVerdict): boolean => verdict.kind === 'Hold' && holdOptions(verdict.holds).includes(APPROVE)
    const approvalStreams = (verdict: GateVerdict): readonly string[] => (verdict.kind === 'Hold' ? approvalsOf(verdict.holds).map(approval => approval.stream) : [])

    test(`over ${lines.length} lines and ${markings.length} markings each`, async () => {
      const violations = lines.flatMap(line =>
        markings.flatMap(marked => {
          const before = gateVerdict(line)
          const after = gateVerdict(marking(line, marked))
          const found: string[] = []
          if (before.kind === 'Hold' && after.kind === 'Pass') found.push('a hold became a pass')
          if (offersApprove(after) && !offersApprove(before)) found.push('"Approve publishing" was added')
          if (approvalStreams(after).some(stream => marked.has(must(streamName(stream))) || !approvalStreams(before).includes(stream))) found.push('an approval names a marked or a new stream')
          return found.map(why => `${why}: ${JSON.stringify(line)} marked ${JSON.stringify([...marked])}`)
        }),
      )
      expect(violations).toEqual([])
    })
  })

  // FR-004, FR-005, SC-003: the dialog never offers an approval on a lead stream
  describe('the dialog', () => {
    const LEAD_BOUND: Hold = { kind: 'LeadStream', head: 'git push', stream: BOUND, via: 'Bound' }
    const LEAD_TARGET: Hold = { kind: 'LeadStream', head: 'git push', stream: TARGET, via: 'Target' }
    const UNREADABLE: Hold = { kind: 'Unreadable', head: 'gh pr create', failure: TARGET_FAILED }
    const UNREVIEWED: Hold = { kind: 'Unreviewed', head: 'gh pr create', stream: OTHER }

    for (const [name, holds] of [
      ['a bound lead hold', [LEAD_BOUND]],
      ['a target lead hold', [LEAD_TARGET]],
      ['two lead holds', [LEAD_TARGET, LEAD_BOUND]],
      ['a lead hold and an unreadable journal', [LEAD_BOUND, UNREADABLE]],
    ] as const) {
      test(`${name}: Refuse and Let it through once only; no approval; the approve label typed refuses`, async () => {
        expect(holdOptions(holds)).toEqual([REFUSE, ONCE])
        expect(approvalsOf(holds)).toEqual([])
        expect(holdAnswerOf(holds, APPROVE)).toBe('Refuse')
        expect(holdAnswerOf(holds, ONCE)).toBe('Once')
        expect(holdQuestion(holds)).not.toContain(APPROVE)
      })
    }

    test('a lead hold and an unreviewed work stream: "Approve publishing" is offered, and it records on the work stream only', async () => {
      const holds = [LEAD_BOUND, UNREVIEWED] as const
      expect(holdOptions(holds)).toEqual([REFUSE, ONCE, APPROVE])
      expect(approvalsOf(holds)).toEqual([{ stream: OTHER, heads: ['gh pr create'] }])
      expect(approvalArgs(approvalsOf(holds)[0] ?? { stream: OTHER, heads: ['gh pr create'] })).toContain('feature/other')
      expect(holdQuestion(holds)).toContain(`"${APPROVE}" records your approval on stream feature/other;`)
      expect(holdQuestion(holds)).not.toContain(`records your approval on stream feature/bound`)
    })
  })

  // SC-004, FR-006, FR-007: the texts name the lead stream and only steps that work on it
  describe('the texts', () => {
    const NAME = must(streamName('lead/x'))
    const bound = (head: PublishHead): Hold => ({ kind: 'LeadStream', head, stream: NAME, via: 'Bound' })
    const target = (head: PublishHead): Hold => ({ kind: 'LeadStream', head, stream: NAME, via: 'Target' })
    const UNREADABLE: Hold = { kind: 'Unreadable', head: 'gh pr create', failure: TARGET_FAILED }
    const UNREVIEWED: Hold = { kind: 'Unreviewed', head: 'gh pr create', stream: OTHER }
    const TARGET_ONCE = '"Let it through once" passes this gate only: another gate may still hold the command'
    /** Every backticked span of a text: a `!` command line would be one. */
    const spans = (text: string): readonly string[] => [...text.matchAll(/`([^`]*)`/g)].map(found => found[1] ?? '')

    const leadLines: readonly (readonly [string, readonly [Hold, ...Hold[]], boolean])[] = [
      ['one bound lead hold', [bound('git push')], false],
      ['one target lead hold', [target('git push')], true],
      ['two commands on a bound lead stream', [bound('git push'), bound('gh pr create')], false],
      ['a lead hold and an unreadable journal', [bound('git push'), UNREADABLE], false],
      ['a target and a bound lead hold', [target('git push'), bound('glab mr create')], true],
    ]
    for (const [name, holds, isTarget] of leadLines) {
      test(`${name}: the question and the deny name the stream, "lead stream" and the user's \`!\`; no review-verdict, no go-requested, no command line with the name`, async () => {
        for (const text of [holdQuestion(holds), denyReason(holds)]) {
          expect(text).toContain('lead/x')
          expect(text).toContain('lead stream')
          expect(text).toContain("the user's own `!` command")
          expect(text).toContain('A lead stream takes no go, so no review verdict and no approval opens a publish there')
          expect(text).not.toContain('review-verdict')
          expect(text).not.toContain('go-requested')
          expect(text).not.toContain('--stream')
          expect(spans(text).filter(span => span.includes('!'))).toEqual(spans(text).filter(span => span === '!'))
          expect(spans(text).some(span => span.includes('lead/x'))).toBe(false)
          if (isTarget) expect(text).toContain(TARGET_ONCE)
          else expect(text).not.toContain(TARGET_ONCE)
          // the text promises nothing about another gate's version or directory
          expect(text).not.toMatch(/shipgate 0\./)
          expect(text).not.toContain('command gate')
        }
        const deny = denyReason(holds)
        expect(deny).toContain('Never record a go on their behalf')
        expect(deny).not.toContain(APPROVE)
      })
    }

    test('one bound lead hold reads in full as designed', async () => {
      expect(holdQuestion([bound('git push')])).toBe(
        'shipgate-hud holds `git push` for stream lead/x, a lead stream. A lead stream takes no go, so no review verdict and no approval opens a publish ' +
          'there (shipgate ADR 0053, amendment A). This gate could not tie the command to the branch of one work stream, so it checked the stream this ' +
          'session is bound to. In the checkout of the work stream it belongs to, the command publishes on that stream\'s go; the user\'s own `!` ' +
          'command also runs it. "Let it through once" records nothing. Let it through?',
      )
    })

    test('a bound lead hold sends the model to the work stream\'s checkout or to the user', async () => {
      const deny = denyReason([bound('git push')])
      expect(deny).toContain('shipgate-hud refused `git push` for stream lead/x, a lead stream.')
      expect(deny).toContain('Run the command in the checkout of the work stream it belongs to, where that stream\'s go works')
      expect(deny).toContain('or stop and ask the user')
    })

    test('a target lead hold says only what is true in every case: "Let it through once" passes this gate only, another gate may still hold it, the user\'s `!` runs it', async () => {
      for (const text of [holdQuestion([target('git push')]), denyReason([target('git push')])]) {
        expect(text).toContain(
          'For a publish of a lead stream\'s own branch, "Let it through once" passes this gate only: another gate may still hold the command, ' +
            "and the user's own `!` command runs it.",
        )
        expect(text).not.toMatch(/shipgate 0\./)
        expect(text).not.toContain('only the user\'s own `!` command runs it')
      }
      const deny = denyReason([target('git push')])
      expect(deny).toContain('Check that the command names the branch you meant')
      expect(deny).not.toContain('to the user, or stop and ask the user')
    })

    test('a stream two journal reads disagree on, held as unreviewed and as a lead stream on one line: no approval is offered or recorded on it', async () => {
      const holds = [{ kind: 'Unreviewed', head: 'git push', stream: NAME }, bound('gh pr create')] as const
      expect(holdOptions(holds)).toEqual([REFUSE, ONCE])
      expect(approvalsOf(holds)).toEqual([])
      expect(holdAnswerOf(holds, APPROVE)).toBe('Refuse')
      expect(denyReason(holds)).not.toContain('review-verdict')
    })

    test('every lead text holds no shipgate version claim', async () => {
      const lines: readonly (readonly [Hold, ...Hold[]])[] = [[bound('git push')], [target('git push')], [target('git push'), bound('gh pr create')], [bound('git push'), UNREVIEWED]]
      const texts = lines.flatMap(holds => [holdQuestion(holds), denyReason(holds)])
      expect(texts.filter(text => /shipgate 0\./.test(text))).toEqual([])
    })

    test('an unreviewed hold on a stream a lead hold of the line names is named as a lead stream', async () => {
      const holds = [{ kind: 'Unreviewed', head: 'git push', stream: NAME }, bound('gh pr create')] as const
      for (const text of [holdQuestion(holds), denyReason(holds)]) {
        expect(text).toContain('`git push` for stream lead/x, a lead stream')
        expect(text).toContain('`gh pr create` for stream lead/x, a lead stream')
      }
    })

    test('a lead hold beside an unreviewed work stream: the work stream keeps its review step and its approval; the lead stream gets neither', async () => {
      const holds = [bound('git push'), UNREVIEWED] as const
      const deny = denyReason(holds)
      expect(deny).toContain('`git push` for stream lead/x, a lead stream')
      expect(deny).toContain('`gh pr create` for stream feature/other')
      expect(deny).toContain('journal.py append --type review-verdict')
      expect(deny).toContain('For stream feature/other, finish the review')
      expect(deny).not.toMatch(/for stream lead\/x, finish the review/i)
      expect(deny).toContain('Never record a go on their behalf')
      const question = holdQuestion(holds)
      expect(question).toContain('A lead stream takes no go')
      expect(question).toContain(`"${APPROVE}" records your approval on stream feature/other;`)
    })
  })
})

// #58, HUD ADR 0005 amendment B: a stream that records a briefed security pass holds with its own kind
describe('gateVerdict: the security-review, not-ready and finding holds (#58, HUD ADR 0005 amendment B)', () => {
  const TARGET = must(streamName('feature/target'))
  const BOUND = must(streamName('feature/bound'))
  const OTHER = must(streamName('feature/other'))
  const BRANCH = must(branchName('feature/target'))
  const OTHER_BRANCH = must(branchName('feature/other'))
  const AUTHORIZED: PublishAuthorization = { kind: 'authorized', by: 'gate-decision', seq: must(eventSeq(9)), at: must(isoTime('2026-12-14T10:00:00Z')) }
  const HELD: PublishAuthorization = { kind: 'held' }
  const held = (reason: PublishHoldReason): PublishAuthorization => ({ kind: 'held', reason })
  const FAILED: RunFailure = { kind: 'Exited', exitCode: 1, stderr: 'database is locked' }
  const REASONS: readonly (readonly [PublishHoldReason, Hold['kind']])[] = [
    ['security-review', 'SecurityReview'],
    ['not-ready', 'NotReady'],
    ['builtin-finding', 'BuiltinFinding'],
  ]
  const heads: readonly PublishHead[] = ['git push', 'gh pr create', 'glab mr create']

  for (const head of heads) {
    const command: PublishCommand = { head, dir: { kind: 'Shell' }, ref: { kind: 'Head' } }
    for (const [reason, kind] of REASONS) {
      test(`${head}: a target held with "${reason}" → Hold ${kind}, whatever the bound`, async () => {
        for (const bound of [{ kind: 'None' }, { kind: 'Stream', stream: BOUND, publish: AUTHORIZED }, { kind: 'Unknown', failure: FAILED }] as const) {
          expect(gateVerdict({ kind: 'Target', targets: [{ command, target: { kind: 'Stream', branch: BRANCH, stream: TARGET, publish: held(reason) } }], bound })).toEqual({
            kind: 'Hold',
            holds: [{ kind, head, stream: TARGET }],
          })
        }
      })
      test(`${head}: a target with no stream falls back to a bound stream held with "${reason}" → Hold ${kind}`, async () => {
        for (const target of [{ kind: 'NoStream', branch: BRANCH }, { kind: 'Unresolved', why: '`--all` pushes every branch' }] as const) {
          expect(gateVerdict({ kind: 'Target', targets: [{ command, target }], bound: { kind: 'Stream', stream: BOUND, publish: held(reason) } })).toEqual({
            kind: 'Hold',
            holds: [{ kind, head, stream: BOUND }],
          })
        }
      })
    }
    test(`${head}: a held stream with no reason (a shipgate older than 0.61.0) holds Unreviewed, as in 0.14.2`, async () => {
      expect(gateVerdict({ kind: 'Target', targets: [{ command, target: { kind: 'Stream', branch: BRANCH, stream: TARGET, publish: HELD } }], bound: { kind: 'None' } })).toEqual({
        kind: 'Hold',
        holds: [{ kind: 'Unreviewed', head, stream: TARGET }],
      })
    })
  }

  test('a lead stream holds with the lead hold, whatever its reason: the lead hold comes first (amendment B6)', async () => {
    const command: PublishCommand = { head: 'git push', dir: { kind: 'Shell' }, ref: { kind: 'Head' } }
    expect(gateVerdict({ kind: 'Target', targets: [{ command, target: { kind: 'LeadStream', branch: BRANCH, stream: TARGET } }], bound: { kind: 'Stream', stream: BOUND, publish: held('security-review') } })).toEqual({
      kind: 'Hold',
      holds: [{ kind: 'LeadStream', head: 'git push', stream: TARGET, via: 'Target' }],
    })
  })

  // FR-021 (c): adding a reason to a held stream never turns a hold into a pass. Generated lines
  // of one to three publish commands over held, authorized, unread, lead and streamless targets.
  describe('the flip law: a reason on a held stream never turns a hold into a pass, and never adds a recording answer', () => {
    const push: PublishCommand = { head: 'git push', dir: { kind: 'Shell' }, ref: { kind: 'Head' } }
    const pr: PublishCommand = { head: 'gh pr create', dir: { kind: 'Shell' }, ref: { kind: 'Branch', name: 'feature/other' } }
    const genTarget: Gen<TargetBinding> = pick<TargetBinding>([
      { kind: 'Stream', branch: BRANCH, stream: TARGET, publish: HELD },
      { kind: 'Stream', branch: BRANCH, stream: TARGET, publish: AUTHORIZED },
      { kind: 'Stream', branch: OTHER_BRANCH, stream: OTHER, publish: HELD },
      { kind: 'Stream', branch: OTHER_BRANCH, stream: OTHER, publish: AUTHORIZED },
      { kind: 'NoStream', branch: BRANCH },
      { kind: 'Unresolved', why: '`--tags` pushes every tag' },
      { kind: 'Unknown', failure: FAILED },
      { kind: 'LeadStream', branch: OTHER_BRANCH, stream: OTHER },
    ])
    const genBound: Gen<BoundStream> = pick<BoundStream>([
      { kind: 'Stream', stream: BOUND, publish: HELD },
      { kind: 'Stream', stream: BOUND, publish: AUTHORIZED },
      { kind: 'None' },
      { kind: 'Unknown', failure: FAILED },
      { kind: 'LeadStream', stream: BOUND },
    ])
    const genReason: Gen<PublishHoldReason | null> = pick<PublishHoldReason | null>([null, 'security-review', 'not-ready', 'builtin-finding'])
    interface FlipCase {
      readonly line: GateInputs
      readonly reasons: Readonly<Record<string, PublishHoldReason | null>>
    }
    const genCase: Gen<FlipCase> = rng => {
      const [first, ...rest] = listOf(genTarget, 1, 3)(rng)
      const line: GateInputs = {
        kind: 'Target',
        targets: [{ command: push, target: first ?? { kind: 'NoStream', branch: BRANCH } }, ...rest.map((target, index) => ({ command: index % 2 === 0 ? pr : push, target }))],
        bound: genBound(rng),
      }
      return { line, reasons: { [TARGET]: genReason(rng), [OTHER]: genReason(rng), [BOUND]: genReason(rng) } }
    }
    const withReason = (publish: PublishAuthorization, reason: PublishHoldReason | null | undefined): PublishAuthorization =>
      publish.kind === 'held' && reason !== null && reason !== undefined ? { kind: 'held', reason } : publish
    const reasoned = ({ line, reasons }: FlipCase): GateInputs => {
      if (line.kind !== 'Target') return line
      const target = (binding: TargetBinding): TargetBinding => (binding.kind === 'Stream' ? { ...binding, publish: withReason(binding.publish, reasons[binding.stream]) } : binding)
      const bound: BoundStream = line.bound.kind === 'Stream' ? { ...line.bound, publish: withReason(line.bound.publish, reasons[line.bound.stream]) } : line.bound
      const [first, ...rest] = line.targets
      return { kind: 'Target', targets: [{ ...first, target: target(first.target) }, ...rest.map(one => ({ ...one, target: target(one.target) }))], bound }
    }
    const heldHeads = (verdict: GateVerdict): readonly string[] => (verdict.kind === 'Hold' ? verdict.holds.map(hold => hold.head) : [])

    test('over 600 generated lines', async () => {
      forAll(5801, 600, genCase, input => {
        const before = gateVerdict(input.line)
        const after = gateVerdict(reasoned(input))
        const found: string[] = []
        if (before.kind === 'Hold' && after.kind === 'Pass') found.push('a hold became a pass')
        if (before.kind === 'Pass' && after.kind === 'Hold') found.push('a pass became a hold')
        if (heldHeads(after).join() !== heldHeads(before).join()) found.push('the held commands changed')
        if (after.kind === 'Hold' && holdOptions(after.holds).includes(APPROVE) && !(before.kind === 'Hold' && holdOptions(before.holds).includes(APPROVE))) found.push('"Approve publishing" was added')
        expect(found).toEqual([])
      })
    })
  })

  // FR-015 (a), (b), (d): the options over generated hold lines
  describe('the options laws over generated hold lines', () => {
    const LEAD = must(streamName('lead/x'))
    const genStream: Gen<StreamName> = pick<StreamName>([TARGET, OTHER, BOUND, LEAD])
    const genHead: Gen<PublishHead> = pick<PublishHead>(['git push', 'gh pr create', 'glab mr create'])
    const genHold: Gen<Hold> = rng => {
      const head = genHead(rng)
      const stream = genStream(rng)
      switch (int(0, 6)(rng)) {
        case 0:
          return { kind: 'Unreviewed', head, stream }
        case 1:
        case 2:
          return { kind: 'SecurityReview', head, stream }
        case 3:
          return { kind: 'NotReady', head, stream }
        case 4:
          return { kind: 'BuiltinFinding', head, stream }
        case 5:
          return { kind: 'LeadStream', head, stream: LEAD, via: bool(rng) ? 'Target' : 'Bound' }
        default:
          return { kind: 'Unreadable', head, failure: { kind: 'Cut' } }
      }
    }
    const genHolds: Gen<readonly [Hold, ...Hold[]]> = rng => {
      const [first, ...rest] = listOf(genHold, 1, 4)(rng)
      return [first ?? { kind: 'SecurityReview', head: 'git push', stream: TARGET }, ...rest]
    }
    const isFinding = (hold: Hold): boolean => hold.kind === 'NotReady' || hold.kind === 'BuiltinFinding'
    const leadStreams = (holds: readonly Hold[]): readonly StreamName[] => holds.flatMap(hold => (hold.kind === 'LeadStream' ? [hold.stream] : []))
    const securityStreams = (holds: readonly Hold[]): readonly StreamName[] => [...new Set(holds.flatMap(hold => (hold.kind === 'SecurityReview' ? [hold.stream] : [])))]

    test('over 1000 generated lines: at most one recording answer, none past a finding, none on a lead stream, the waiver only on a line of security-review holds', async () => {
      forAll(5802, 1000, genHolds, holds => {
        const options = holdOptions(holds)
        const leads = leadStreams(holds)
        const recorded = [...approvalsOf(holds).map(approval => approval.stream), ...waiversOf(holds).map(waiver => waiver.stream)]
        const isAllSecurity = holds.every(hold => hold.kind === 'SecurityReview')
        const found: string[] = []
        if (options.includes(APPROVE) && options.includes(WAIVE)) found.push('(a) both recording answers are offered')
        if (holds.some(isFinding) && (options.length !== 2 || approvalsOf(holds).length > 0 || waiversOf(holds).length > 0)) found.push('(b) a recording answer on a line that holds a finding')
        if (holds.some(isFinding) && (holdAnswerOf(holds, APPROVE) !== 'Refuse' || holdAnswerOf(holds, WAIVE) !== 'Refuse')) found.push('(b) a typed recording label passes a line that holds a finding')
        if (recorded.some(stream => leads.includes(stream))) found.push('(d) an answer records on a lead stream')
        if (options.includes(WAIVE) !== isAllSecurity || canWaive(holds) !== isAllSecurity) found.push('the waiver is offered on a line that holds anything but the security review')
        if (isAllSecurity && JSON.stringify(waivedStreams(holds)) !== JSON.stringify(securityStreams(holds))) found.push('the waiver does not record on each security-review stream, once, in order')
        if (canApprove(holds) !== options.includes(APPROVE)) found.push('canApprove disagrees with the options')
        if (holdAnswerOf(holds, WAIVE) === 'Waive' && !options.includes(WAIVE)) found.push('a waiver not offered was taken')
        if (holdAnswerOf(holds, APPROVE) === 'Approve' && !options.includes(APPROVE)) found.push('an approval not offered was taken')
        if (holdQuestion(holds).includes(WAIVE) && !options.includes(WAIVE) && !holds.some(hold => hold.kind === 'SecurityReview')) found.push('a line with no security-review hold names the waiver')
        expect(found).toEqual([])
      })
    })
  })

  describe('the dialog', () => {
    const SR_A: Hold = { kind: 'SecurityReview', head: 'git push', stream: TARGET }
    const SR_A_PR: Hold = { kind: 'SecurityReview', head: 'gh pr create', stream: TARGET }
    const SR_B: Hold = { kind: 'SecurityReview', head: 'git push', stream: OTHER }
    const NR: Hold = { kind: 'NotReady', head: 'git push', stream: OTHER }
    const BF: Hold = { kind: 'BuiltinFinding', head: 'gh pr create', stream: OTHER }
    const UNREVIEWED: Hold = { kind: 'Unreviewed', head: 'gh pr create', stream: BOUND }
    const CUT: Hold = { kind: 'Unreadable', head: 'git push', failure: { kind: 'Cut' } }
    const LEAD_A: Hold = { kind: 'LeadStream', head: 'gh pr create', stream: TARGET, via: 'Target' }

    test('a line of security-review holds offers the waiver, and the waiver label means Waive', async () => {
      expect(holdOptions([SR_A])).toEqual([REFUSE, ONCE, WAIVE])
      expect(holdOptions([SR_A, SR_B])).toEqual([REFUSE, ONCE, WAIVE])
      expect(holdAnswerOf([SR_A], WAIVE)).toBe('Waive')
      expect(holdAnswerOf([SR_A], APPROVE)).toBe('Refuse')
      expect(holdAnswerOf([SR_A], 'publish without the built-in review')).toBe('Refuse')
      expect(holdAnswerOf([SR_A], ONCE)).toBe('Once')
      expect(canWaive([SR_A])).toBe(true)
      expect(canApprove([SR_A])).toBe(false)
    })

    for (const [name, holds] of [
      ['a not-ready line', [NR]],
      ['a finding line', [BF]],
      ['a security-review hold beside a not-ready hold', [SR_A, NR]],
      ['a security-review hold beside a finding', [SR_A, BF]],
      ['an unreviewed stream beside a not-ready hold', [UNREVIEWED, NR]],
      ['an unreviewed stream beside a finding', [UNREVIEWED, BF]],
      ['a security-review hold beside an unreadable journal', [SR_A, CUT]],
      ['a security-review hold beside a lead hold on its stream', [SR_A, LEAD_A]],
    ] as const) {
      test(`${name}: Refuse and Let it through once only; both recording labels typed refuse; nothing recorded`, async () => {
        expect(holdOptions(holds)).toEqual([REFUSE, ONCE])
        expect(holdAnswerOf(holds, WAIVE)).toBe('Refuse')
        expect(holdAnswerOf(holds, APPROVE)).toBe('Refuse')
        expect(approvalsOf(holds)).toEqual([])
        expect(waiversOf(holds)).toEqual([])
        expect(holdQuestion(holds)).not.toContain(`"${APPROVE}" records`)
        expect(holdQuestion(holds)).not.toContain(`"${WAIVE}" records`)
      })
    }

    test('an unreviewed stream beside a security-review hold: "Approve publishing", which records on the unreviewed stream only; no waiver', async () => {
      const holds = [SR_A, UNREVIEWED] as const
      expect(holdOptions(holds)).toEqual([REFUSE, ONCE, APPROVE])
      expect(approvalsOf(holds)).toEqual([{ stream: BOUND, heads: ['gh pr create'] }])
      expect(holdAnswerOf(holds, WAIVE)).toBe('Refuse')
      expect(holdAnswerOf(holds, APPROVE)).toBe('Approve')
      expect(holdQuestion(holds)).toContain(`"${APPROVE}" records your approval on stream feature/bound and lets the whole line through this gate; it records no waiver for stream feature/target;`)
      expect(holdQuestion(holds)).not.toContain(`"${WAIVE}" records`)
    })

    test('the readers with no exhaustive switch: unreviewedStreams and canApprove take no new kind as unreviewed', async () => {
      expect(unreviewedStreams([SR_A, NR, BF, UNREVIEWED])).toEqual([BOUND])
      expect(unreviewedStreams([SR_A, NR, BF])).toEqual([])
      expect(canApprove([SR_A, NR, BF])).toBe(false)
      expect(canApprove([UNREVIEWED, SR_A])).toBe(true)
      expect(canApprove([UNREVIEWED, NR])).toBe(false)
      expect(canApprove([UNREVIEWED, BF])).toBe(false)
    })

    test('one waiver per security-review stream, in line order; a stream held twice once, with both heads', async () => {
      expect(waiversOf([SR_B, SR_A, SR_A_PR])).toEqual([
        { stream: OTHER, heads: ['git push'] },
        { stream: TARGET, heads: ['git push', 'gh pr create'] },
      ])
      expect(waivedStreams([SR_B, SR_A, SR_A_PR])).toEqual([OTHER, TARGET])
    })

    test('waivedStreams leaves out a stream a lead hold of the line names, and waiversOf records nothing on a line the waiver is not offered on', async () => {
      expect(waivedStreams([SR_A, LEAD_A, SR_B])).toEqual([OTHER])
      expect(waiversOf([SR_A, LEAD_A, SR_B])).toEqual([])
      expect(waiversOf([SR_A, LEAD_A])).toEqual([])
      expect(waiversOf([UNREVIEWED, CUT])).toEqual([])
    })

    test('the waiver record: exactly the payload of FR-016, on the stream, by the user, well under 1 KB', async () => {
      const [waiver] = waiversOf([SR_A, SR_A_PR])
      if (waiver === undefined) throw new Error('no waiver')
      expect(JSON.parse(waiverData(waiver))).toEqual({
        gate: 'security-review',
        decision: 'waived',
        raised_by: 'user',
        mode: 'ask',
        source: 'dialog',
        question: 'git push and gh pr create without the built-in /security-review, from the shipgate-hud publish gate',
      })
      expect(Object.keys(JSON.parse(waiverData(waiver)))).toEqual(['gate', 'decision', 'raised_by', 'mode', 'source', 'question'])
      expect(waiverArgs(waiver)).toEqual(['append', '--stream=feature/target', '--type', 'gate-decision', '--actor', 'user', '--data', waiverData(waiver)])
      expect(waiverData(waiver).length).toBeLessThan(1024)
    })

    // F1: the stream rides in one argument, as shipgate's `_suggest` prints it, so a name that starts with `-` is never read as an option
    test('the waiver args carry the stream as one `--stream=<name>` argument, also for a stream that starts with `-`', async () => {
      const odd = must(streamName('-odd'))
      const [waiver] = waiversOf([{ kind: 'SecurityReview', head: 'git push', stream: odd }])
      if (waiver === undefined) throw new Error('no waiver')
      expect(waiverArgs(waiver)).toEqual([
        'append',
        '--stream=-odd',
        '--type',
        'gate-decision',
        '--actor',
        'user',
        '--data',
        '{"gate":"security-review","decision":"waived","raised_by":"user","mode":"ask","source":"dialog","question":"git push without the built-in /security-review, from the shipgate-hud publish gate"}',
      ])
    })
  })

  // FR-017, FR-018: the texts
  describe('the texts', () => {
    const X = must(streamName('feature/x'))
    const SR: Hold = { kind: 'SecurityReview', head: 'git push', stream: X }
    const NR: Hold = { kind: 'NotReady', head: 'git push', stream: X }
    const BF: Hold = { kind: 'BuiltinFinding', head: 'git push', stream: X }
    const UNREVIEWED: Hold = { kind: 'Unreviewed', head: 'gh pr create', stream: OTHER }
    const ONCE_ONLY = "passes this gate only: another gate may still hold the command."
    /** Every backticked span of a text: a `!` command line would be one. */
    const spans = (text: string): readonly string[] => [...text.matchAll(/`([^`]*)`/g)].map(found => found[1] ?? '')
    /** No backticked span is a command line with a stream's name, and no `!` span is more than the `!` itself. */
    const hasNoCommandLine = (text: string, name: string): boolean => spans(text).every(span => !span.includes(name) && (!span.includes('!') || span === '!'))

    for (const [name, hold] of [
      ['security-review', SR],
      ['not-ready', NR],
      ['finding', BF],
    ] as const) {
      test(`the ${name} hold: the question and the deny name the stream, the user's own \`!\` command and "Let it through once" for this gate only; no command line with the stream's name`, async () => {
        for (const text of [holdQuestion([hold]), denyReason([hold])]) {
          expect(text).toContain('stream feature/x')
          expect(text).toContain("the user's own `!` command")
          expect(text).toContain('"Let it through once"')
          expect(text).toContain(ONCE_ONLY)
          expect(text).toContain('briefed security pass')
          expect(text).toContain('built-in `/security-review`')
          expect(hasNoCommandLine(text, 'feature/x')).toBe(true)
          expect(text).not.toContain('--stream')
          expect(text).not.toMatch(/shipgate 0\./)
        }
        const deny = denyReason([hold])
        expect(deny).toMatch(/never recorded on their behalf|Never record a go, a verdict or a waiver on their behalf/)
        expect(deny).not.toContain(`"${APPROVE}" in the dialog`)
      })
    }

    test('the security-review hold names the waiver label, the built-in run and the waiver it records; no MISSING approval', async () => {
      const question = holdQuestion([SR])
      expect(question).toContain(`"${WAIVE}" records your waiver of the built-in run on stream feature/x;`)
      expect(question).not.toContain('No waiver')
      const deny = denyReason([SR])
      expect(deny).toContain(`"${WAIVE}" in the dialog this gate shows`)
      expect(deny).toContain('`gate: security-review`')
      expect(deny).toContain('"kind": "builtin"')
      expect(deny).not.toContain('`gate: publish`')
    })

    for (const [name, hold, needs] of [
      ['not-ready', NR, ['fix round', 'false positive', 'not-ready']],
      ['finding', BF, ['fix commit', 'found something', 'false positive']],
    ] as const) {
      test(`the ${name} hold says no waiver applies, names its way forward, and holds no waiver label`, async () => {
        for (const text of [holdQuestion([hold]), denyReason([hold])]) {
          expect(text).toContain('No waiver applies')
          for (const need of needs) expect(text).toContain(need)
          expect(text).not.toContain(WAIVE)
          expect(text).not.toContain(APPROVE)
        }
      })
    }

    test('FR-018: the unreviewed hold states the true condition: the newest verdict since the last task-done is ready, a forced one does not count, or the approval', async () => {
      const text = holdReason([{ kind: 'Unreviewed', head: 'git push', stream: X }])
      expect(text).toContain('a `review-verdict` with `verdict: ready` that is the newest verdict since the last `task-done` (a forced one does not count)')
      expect(text).toContain("or the user's approval: a `gate-decision` with `gate: publish`")
    })

    test('the security-review hold reads in full as designed', async () => {
      expect(holdQuestion([SR])).toBe(
        'shipgate-hud holds `git push` for stream feature/x. Stream feature/x records a briefed security pass and no ready built-in `/security-review` verdict ' +
          "since the last `task-done`. Publishing there needs that verdict, or the user's waiver of the built-in run: \"Publish without the built-in review\" in " +
          "the dialog this gate shows, or the user's own `!` command. \"Publish without the built-in review\" records your waiver of the built-in run on stream " +
          "feature/x; \"Let it through once\" records nothing and passes this gate only: another gate may still hold the command. " +
          'Let it through?',
      )
    })

    test('a mixed line: an unreviewed stream, a not-ready hold and a lead hold: each named with its way forward; MISSING for the unreviewed stream only; no recording answer', async () => {
      const lead: Hold = { kind: 'LeadStream', head: 'glab mr create', stream: must(streamName('lead/x')), via: 'Bound' }
      const holds = [UNREVIEWED, NR, lead] as const
      expect(holdOptions(holds)).toEqual([REFUSE, ONCE])
      for (const text of [holdQuestion(holds), denyReason(holds)]) {
        expect(text).toContain('`gh pr create` for stream feature/other')
        expect(text).toContain('`git push` for stream feature/x')
        expect(text).toContain('`glab mr create` for stream lead/x, a lead stream')
        expect(text).toContain('Publishing on stream feature/other needs a `review-verdict` with `verdict: ready`')
        expect(text).toContain('No waiver applies')
        expect(text).toContain('A lead stream takes no go')
        expect(text).toContain(ONCE_ONLY)
        expect(text).not.toContain(WAIVE)
      }
      const deny = denyReason(holds)
      expect(deny).toContain('For stream feature/other, finish the review')
      expect(deny).toContain('for stream feature/x, fix the finding in a fix round')
      expect(deny).toContain('run the command in the checkout of the work stream it belongs to')
      expect(deny).toContain('Never record a go, a verdict or a waiver on their behalf')
    })

    test('a line of two security-review streams and a finding: the deny lists each step for its streams', async () => {
      const holds = [SR, { kind: 'SecurityReview', head: 'gh pr create', stream: OTHER }, { kind: 'BuiltinFinding', head: 'glab mr create', stream: BOUND }] as const
      const deny = denyReason(holds)
      expect(deny).toContain('For each of stream feature/x and stream feature/other, run the built-in `/security-review` on the commit')
      expect(deny).toContain('for stream feature/bound, run the built-in `/security-review` on the fix commit')
      expect(holdReason(holds)).toContain('Stream feature/x and stream feature/other each record a briefed security pass')
      expect(holdReason(holds)).toContain(`the dialog this gate shows offers "${WAIVE}" only on a line held for the built-in review alone`)
    })

    test('a security-review hold on a stream a lead hold of the line names is named as the lead stream it is, and gets no waiver', async () => {
      const name = must(streamName('lead/x'))
      const holds = [{ kind: 'SecurityReview', head: 'git push', stream: name }, { kind: 'LeadStream', head: 'gh pr create', stream: name, via: 'Bound' }] as const
      for (const text of [holdQuestion(holds), denyReason(holds)]) {
        expect(text).toContain('`git push` for stream lead/x, a lead stream')
        expect(text).not.toContain('Stream lead/x records a briefed security pass')
      }
      expect(waiversOf(holds)).toEqual([])
    })
  })
})

// The full texts of each new hold, one command each, and of a mixed line: a pin for review
describe('the security texts in full (#58, FR-017)', () => {
  const X = must(streamName('feature/x'))
  const OTHER = must(streamName('feature/other'))
  const SR: Hold = { kind: 'SecurityReview', head: 'git push', stream: X }
  const NR: Hold = { kind: 'NotReady', head: 'git push', stream: X }
  const BF: Hold = { kind: 'BuiltinFinding', head: 'git push', stream: X }
  const UNREVIEWED: Hold = { kind: 'Unreviewed', head: 'gh pr create', stream: OTHER }

  test('the security-review deny reads in full as designed', async () => {
    expect(denyReason([SR])).toBe(
      "shipgate-hud refused `git push` for stream feature/x. Stream feature/x records a briefed security pass and no ready built-in `/security-review` verdict since the last `task-done`. Publishing there needs that verdict, or the user's waiver of the built-in run: \"Publish without the built-in review\" in the dialog this gate shows, or the user's own `!` command. Run the built-in `/security-review` on the commit and record its verdict with `journal.py append --type review-verdict` and `\"security_review\": {\"kind\": \"builtin\", \"ref\": \"<sha>\", \"files\": <n>}` (a finding is a not-ready verdict and a fix round), or stop and ask the user: only they waive the built-in run, with \"Publish without the built-in review\" in the dialog this gate shows (it records a `gate-decision` with `gate: security-review` and `source: dialog`) or with their own `!` command; a waiver or a go is never recorded on their behalf. Then run the command again. \"Let it through once\" in the dialog this gate shows passes this gate only: another gate may still hold the command.",
    )
  })

  test('the not-ready question and deny read in full as designed', async () => {
    expect(holdQuestion([NR])).toBe(
      "shipgate-hud holds `git push` for stream feature/x. Stream feature/x records a briefed security pass, and its newest `review-verdict` since the last `task-done` is not-ready. No waiver applies: publishing there waits for a fix round (the fix, its `task-done`, the re-review and a new built-in `/security-review` run on the fix commit), or a new ready verdict that closes the finding as a false positive, a built-in one when the built-in `/security-review` found it. The command still runs with the user's own `!` command. \"Let it through once\" records nothing and passes this gate only: another gate may still hold the command. Let it through?",
    )
    expect(denyReason([NR])).toBe(
      "shipgate-hud refused `git push` for stream feature/x. Stream feature/x records a briefed security pass, and its newest `review-verdict` since the last `task-done` is not-ready. No waiver applies: publishing there waits for a fix round (the fix, its `task-done`, the re-review and a new built-in `/security-review` run on the fix commit), or a new ready verdict that closes the finding as a false positive, a built-in one when the built-in `/security-review` found it. The command still runs with the user's own `!` command. Fix the finding in a fix round: the fix, its `task-done`, the re-review and the built-in `/security-review` on the fix commit; if the finding is a false positive, record a new ready verdict that closes it as rejected, with the built-in run's `\"security_review\": {\"kind\": \"builtin\", \"ref\": \"<sha>\", \"files\": <n>}` when the built-in `/security-review` found it, or stop and ask the user. Never record a go, a verdict or a waiver on their behalf. \"Let it through once\" in the dialog this gate shows passes this gate only: another gate may still hold the command.",
    )
  })

  test('the finding question and deny read in full as designed', async () => {
    expect(holdQuestion([BF])).toBe(
      "shipgate-hud holds `git push` for stream feature/x. Stream feature/x records a briefed security pass, and a built-in `/security-review` run found something and no ready built-in verdict came after it. No waiver applies: publishing there waits for a ready built-in `/security-review` run on the fix commit; a false positive is closed as rejected in that ready verdict. The command still runs with the user's own `!` command. \"Let it through once\" records nothing and passes this gate only: another gate may still hold the command. Let it through?",
    )
    expect(denyReason([BF])).toBe(
      "shipgate-hud refused `git push` for stream feature/x. Stream feature/x records a briefed security pass, and a built-in `/security-review` run found something and no ready built-in verdict came after it. No waiver applies: publishing there waits for a ready built-in `/security-review` run on the fix commit; a false positive is closed as rejected in that ready verdict. The command still runs with the user's own `!` command. Run the built-in `/security-review` on the fix commit and record its ready verdict with `\"security_review\": {\"kind\": \"builtin\", \"ref\": \"<sha>\", \"files\": <n>}`; if its finding is a false positive, close it as rejected in that ready verdict, or stop and ask the user. Never record a go, a verdict or a waiver on their behalf. \"Let it through once\" in the dialog this gate shows passes this gate only: another gate may still hold the command.",
    )
  })

  test('a mixed line of an unreviewed stream and a security-review hold: the question and the deny in full; "Approve publishing" only', async () => {
    expect(holdOptions([UNREVIEWED, SR])).toEqual([REFUSE, ONCE, APPROVE])
    expect(holdQuestion([UNREVIEWED, SR])).toBe(
      "shipgate-hud holds this line: `gh pr create` for stream feature/other; `git push` for stream feature/x. Publishing on stream feature/other needs a `review-verdict` with `verdict: ready` that is the newest verdict since the last `task-done` (a forced one does not count), or the user's approval: a `gate-decision` with `gate: publish`, `raised_by: user`, `decision: publish` and the marker `source: dialog` or `source: shell`, still in force: it ends at the stream's next `task-done`, when the stream is suspended, finished or started again, and when the user answers a later go question with anything but an exact go. Stream feature/x records a briefed security pass and no ready built-in `/security-review` verdict since the last `task-done`. Publishing there needs that verdict, or the user's waiver of the built-in run: the user's own `!` command; the dialog this gate shows offers \"Publish without the built-in review\" only on a line held for the built-in review alone. \"Approve publishing\" records your approval on stream feature/other and lets the whole line through this gate; it records no waiver for stream feature/x; \"Let it through once\" records nothing and passes this gate only: another gate may still hold the command. Let it through?",
    )
    expect(denyReason([UNREVIEWED, SR])).toBe(
      "shipgate-hud refused this line: `gh pr create` for stream feature/other; `git push` for stream feature/x. Publishing on stream feature/other needs a `review-verdict` with `verdict: ready` that is the newest verdict since the last `task-done` (a forced one does not count), or the user's approval: a `gate-decision` with `gate: publish`, `raised_by: user`, `decision: publish` and the marker `source: dialog` or `source: shell`, still in force: it ends at the stream's next `task-done`, when the stream is suspended, finished or started again, and when the user answers a later go question with anything but an exact go. Stream feature/x records a briefed security pass and no ready built-in `/security-review` verdict since the last `task-done`. Publishing there needs that verdict, or the user's waiver of the built-in run: the user's own `!` command; the dialog this gate shows offers \"Publish without the built-in review\" only on a line held for the built-in review alone. For stream feature/other, finish the review and record its verdict with `journal.py append --type review-verdict` (`verdict: ready`); for stream feature/x, run the built-in `/security-review` on the commit and record its verdict with `journal.py append --type review-verdict` and `\"security_review\": {\"kind\": \"builtin\", \"ref\": \"<sha>\", \"files\": <n>}` (a finding is a not-ready verdict and a fix round), or stop and ask the user: only they approve a publish, with \"Approve publishing\" in the dialog this gate shows (it records the `gate-decision` with `source: dialog`) or with their own `!` command (`source: shell`); that approval is never recorded on their behalf. Then run the command again. A waiver is never recorded on their behalf either. \"Let it through once\" in the dialog this gate shows passes this gate only: another gate may still hold the command.",
    )
  })
})

// The lead's rule: a hold text never promises another gate's verdict, and says "passes this gate only" at most once
describe('the security texts promise nothing about another gate (#58)', () => {
  const X = must(streamName('feature/x'))
  const OTHER = must(streamName('feature/other'))
  const LEAD = must(streamName('lead/x'))
  const ONLY = 'passes this gate only'
  const count = (text: string, part: string): number => text.split(part).length - 1
  const lines: readonly (readonly [string, readonly [Hold, ...Hold[]]])[] = [
    ['a security-review line', [{ kind: 'SecurityReview', head: 'git push', stream: X }]],
    ['a not-ready line', [{ kind: 'NotReady', head: 'git push', stream: X }]],
    ['a finding line', [{ kind: 'BuiltinFinding', head: 'git push', stream: X }]],
    ['a security-review hold beside a stream that lacks review', [{ kind: 'Unreviewed', head: 'gh pr create', stream: OTHER }, { kind: 'SecurityReview', head: 'git push', stream: X }]],
    ['a not-ready hold beside a finding and an unread journal', [{ kind: 'NotReady', head: 'git push', stream: X }, { kind: 'BuiltinFinding', head: 'gh pr create', stream: OTHER }, { kind: 'Unreadable', head: 'git push', failure: { kind: 'Cut' } }]],
    ['a security-review hold beside a target lead hold', [{ kind: 'SecurityReview', head: 'git push', stream: X }, { kind: 'LeadStream', head: 'gh pr create', stream: LEAD, via: 'Target' }]],
    ['a not-ready hold beside a bound lead hold', [{ kind: 'NotReady', head: 'git push', stream: X }, { kind: 'LeadStream', head: 'gh pr create', stream: LEAD, via: 'Bound' }]],
    ['a finding beside a target and a bound lead hold', [{ kind: 'BuiltinFinding', head: 'git push', stream: X }, { kind: 'LeadStream', head: 'gh pr create', stream: LEAD, via: 'Target' }, { kind: 'LeadStream', head: 'glab mr create', stream: LEAD, via: 'Bound' }]],
  ]

  for (const [name, holds] of lines) {
    test(`${name}: no text names the command gate or says it "still holds"; "passes this gate only" shows once in each text`, async () => {
      const found = [holdQuestion(holds), denyReason(holds)].flatMap(text => [
        ...(text.includes('command gate') ? [`"command gate" in: ${text}`] : []),
        ...(text.includes('still holds') ? [`"still holds" in: ${text}`] : []),
        ...(count(text, ONLY) === 1 ? [] : [`"${ONLY}" ${count(text, ONLY)} times in: ${text}`]),
      ])
      expect(found).toEqual([])
    })
  }

  test('a security line says only what is true in every case: "Let it through once" passes this gate only, and another gate may still hold the command', async () => {
    const holds = [{ kind: 'SecurityReview', head: 'git push', stream: X }] as const
    expect(holdQuestion(holds)).toContain('"Let it through once" records nothing and passes this gate only: another gate may still hold the command.')
    expect(denyReason(holds)).toContain('"Let it through once" in the dialog this gate shows passes this gate only: another gate may still hold the command.')
  })
})

// F8: "Approve publishing" passes the whole line, so beside a security-review hold it says so, and that it records no waiver
describe('the approve clause beside a security-review hold (#58, review F8)', () => {
  const A = must(streamName('feature/a'))
  const B = must(streamName('feature/b'))
  const C = must(streamName('feature/c'))
  const D = must(streamName('feature/d'))

  test('two streams that lack review and two security-review streams: the approval names both, the whole line, and no waiver for either', async () => {
    const holds: readonly [Hold, ...Hold[]] = [
      { kind: 'SecurityReview', head: 'git push', stream: A },
      { kind: 'Unreviewed', head: 'gh pr create', stream: B },
      { kind: 'SecurityReview', head: 'glab mr create', stream: C },
      { kind: 'Unreviewed', head: 'git push', stream: D },
    ]
    expect(holdOptions(holds)).toEqual([REFUSE, ONCE, APPROVE])
    expect(holdQuestion(holds)).toContain(
      '"Approve publishing" records your approval on stream feature/b and stream feature/d and lets the whole line through this gate; ' +
        'it records no waiver for stream feature/a and stream feature/c; "Let it through once" records nothing',
    )
  })

  test('a line with no security-review hold keeps the approve clause of 0.14.2', async () => {
    const holds: readonly [Hold, ...Hold[]] = [{ kind: 'Unreviewed', head: 'git push', stream: B }]
    expect(holdQuestion(holds)).toBe(`${holdReason(holds)} "Approve publishing" records your approval on stream feature/b; "Let it through once" records nothing. Let it through?`)
  })
})
