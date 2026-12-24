# Changelog

All notable changes to this skill are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this skill adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.2.0] - 2026-12-24

### Added

- The final report names the sessions folder with its size and why it is kept. It lists run folders and lease folders that earlier runs left behind, and deletes one only after the user says yes ([#824](https://github.com/luongnv89/skills/issues/824)).

### Fixed

- A run that stops because a required skill is missing now deletes its temporary lease folder.

## [1.1.1] - 2026-12-21

### Fixed

- The repo sync no longer rewrites a branch the user switched to mid-run. It pulls only when the checkout is on `base`. On any other branch, a detached HEAD included, it runs no fetch, pull, rebase or stash and leaves the branch and working tree untouched. Before Step 1 the run stops `BLOCKED` and asks the user to switch to `base`, because triage would sync that branch by its own rules. After a WAVE it skips the sync and names the branch under `Uncertainty:` in the WAVE report and the final report ([#820](https://github.com/luongnv89/skills/issues/820)).

## [1.1.0] - 2026-12-18

### Added

- Added `--issues N,…`: run the waves on a list of issues instead of every open issue. Triage still reads the whole backlog. A listed issue that triage orders after an open issue outside the list still runs, and the plan and the final report name it. A listed number that is not an open issue is reported and skipped.

## [1.0.1] - 2026-12-18

### Fixed

- Fixed a false rejection of Rex terminals that set `REX_BLOCK` without `REX_SESSION`. The run uses the session that Rex verifies for the current pane through worker teardown.
