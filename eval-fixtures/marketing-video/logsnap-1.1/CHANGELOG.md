# Changelog

## 1.1.0 — 2026-12-08
- New: `logsnap watch` follows a live log and prints a line the moment a never-seen error cluster appears.
- New: `--json` output for every command.
- Faster template masking: a 1 GB log now summarises in 9 s instead of 31 s on the maintainer's laptop (M2, 16 GB).
- Fixed: Windows line endings no longer split clusters.

## 1.0.0 — 2026-10-15
- First public release: template clustering, baselines, stdin support.
