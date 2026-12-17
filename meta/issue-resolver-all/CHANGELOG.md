# Changelog

All notable changes to this skill are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this skill adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.1] - 2026-12-18

### Fixed

- Fixed a false rejection of Rex terminals that set `REX_BLOCK` without `REX_SESSION`. The run uses the session that Rex verifies for the current pane through worker teardown.
