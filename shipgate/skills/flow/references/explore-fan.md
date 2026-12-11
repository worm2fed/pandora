For a feature, do it the feature-dev way:

1. Dispatch **2-3 `code-explorer` agents in parallel**, each with a *different lens*. Example
   lenses: a precedent or similar feature, the architecture and abstractions of the area, the
   current implementation you'll change, the relevant data flow. Distinct lenses find more
   than three explorers that all look the same way.
2. When they return, **read the files they flag yourself**. Don't design or plan from their
   summaries. The explorers locate; you build the real understanding from the actual code.
   This is what keeps Clarify and Design honest.
3. Carry that grounded context (plus the impact map) into Clarify.

Subagents don't read the config files themselves. So paste the config excerpts they need
into each explorer brief (e.g. the knowledge base's stores to recall from, the
security-sensitive areas).

A brief may also carry the risk-signal table for the area it dispatches into
(`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/signals.py" hotspots <area> --by-dir 2`). Decide per
dispatch. The table is context about which code is hot or load-bearing. It is not an
instruction to rank findings by it. The same goes for the workflow path's `brief`. If the
signals are unavailable (see the JSON's `reason`, `trajectory.reason`, `structure.reason`),
leave the table out.

The code graph is available when a signals call in this flow returned `structure.source`
`graph`. A `code_graph` setting of `off` means it is absent. When it is available,
the brief names three graph commands as the explorer's first move, before grep:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/signals.py" graph --repo <repo> explore <words>
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/signals.py" graph --repo <repo> node <symbol|file>
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/signals.py" graph --repo <repo> --json callers <symbol>
```

The brief also says that an `explore` or `node` result counts as a Read of the files it
prints, so the explorer does not Read them again. The same goes for the workflow path's
`brief`. When the code graph is absent, the brief says nothing about codegraph.

Some lenses must read code other than the working tree. Examples: `origin/<integration>` for a
staleness check of a dormant design, another branch, the history of a file. Such a lens names
the ref in its prompt, and you run `git fetch` **before** you dispatch. Explorers read refs
with read-only git (`git show <ref>:<path>`, `log`, `diff`, `grep`). They never fetch or
check out themselves.

Scale it. A one-service change may need one light explorer or none. A cross-cutting feature
warrants the full 2-3.
