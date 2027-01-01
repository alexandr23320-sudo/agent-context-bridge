# Agent Context Bridge

A small, local-first command-line utility for transferring selected project context between AI-assisted coding sessions. Avoid copying entire project folders or chat histories into a new agent. Build a predictable, reviewable Markdown handoff from an explicit list of decision records and notes.

Unlike AGENTS.md, which holds standing project guidance, this tool packages a task-specific snapshot (current decisions, rejected alternatives, blockers, and next steps) for a human to review before handing work to another agent. It complements existing project instructions rather than replacing them.

**Status:** version 0.2.0, early prototype. No production or security certification, no claims of adoption. No network calls and no runtime dependencies. Python 3.10+.

## Quick start

Run directly from this checkout (no installation required):

```sh
python -m context_bridge --root example check
python -m context_bridge --root example pack --output handoff-output.md
```

Open `example/handoff-output.md`, inspect it, and paste the relevant parts into your next coding session. The demo contains only fictional project data.

For your own project, install into a virtual environment with `python -m pip install .` or run from the checkout with an absolute `--root`:

```sh
context-bridge --root /path/to/project init
# Edit handoff.json and remove any missing or unnecessary files.
context-bridge --root /path/to/project check
context-bridge --root /path/to/project pack --output handoff-output.md
```

Configuration:

```json
{"version": 1, "include": ["README.md", "docs/decisions.md", "docs/next.md"]}
```

## Compare handoff revisions

Use a digest-only baseline to find which explicitly selected documents changed before the next handoff:

```sh
python -m context_bridge --root example snapshot --output baseline.json
# Edit the selected notes or the allowlist.
python -m context_bridge --root example diff --baseline baseline.json
```

The comparison lists added, removed, changed, and unchanged paths in deterministic JSON.
Changed means the original source bytes differ, including line-ending changes.
Neither command emits document content; filenames and hashes can still disclose information.
Keep the baseline JSON in the project root, and review it before sharing.
Both commands apply the same allowlist validation and sensitive-data checks as `pack`.
A removed path means it is no longer in the active allowlist; a missing still-selected file blocks the comparison.

## Design principles

- Explicit allowlist: no recursive directory scanning, no chat history harvesting.
- Local only: nothing is uploaded or transmitted.
- Fail closed: missing documents, path traversal, hidden directories, symlinks, oversized files, invalid UTF-8, and suspicious credential patterns block the entire bundle.
- Source manifest and stable SHA-256: verify which file revisions formed the handoff.
- Deterministic Markdown, no silent truncation; configurable character budget.
- Instructions from source documents are fenced as reference data, not new authority for the receiving assistant.

## Privacy and limitations

This is **not** a comprehensive secrets scanner or personal-data detector. It checks some common key formats, credential assignments and email addresses. It can both miss sensitive data and flag harmless examples. It does not detect all names, addresses, phone numbers, private business details, proprietary code, or prompt injection. Select only files you are authorized to share, read the generated bundle, and remove sensitive content before sending it anywhere. Run only on a trusted project directory you control; do not use it with a concurrently modified hostile filesystem. Output stays local and is never overwritten.

A blocked check reports only the affected path and pattern label, not the matched value. File names themselves may disclose context: keep filenames generic. A character budget is not a model token count.

## Development

```sh
python -m unittest discover -s tests -v
```

The examples are fictional; please do not file issues with real credentials or private customer information. Contributions should include tests for both normal and blocked paths.

## Roadmap

- Document a cross-agent handoff convention with richer but optional status metadata.
- Improve test coverage on Windows and macOS.
- Improve the digest-only comparison with an optional human-readable display.
- Collect reproducible user feedback before expanding beyond documentation handoffs.

## License

MIT — see [LICENSE](LICENSE).
