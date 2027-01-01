# Changelog

## 0.2.0

- Save a local digest-only manifest with `snapshot`, and compare it with the current explicit allowlist using `diff`.
- Validate baseline paths and hashes; preserve the existing fail-closed checks, no-overwrite behavior, and lack of runtime dependencies.
- Document the comparison in English and Russian and add regression tests.

## 0.1.0

- Initial local-first Markdown handoff utility with explicit document selection and source hashes.
