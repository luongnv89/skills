# Docker image builds: layer caching

Read this when a workflow builds a container image, when the CI Speed Audit finds a Dockerfile, or when the user asks to review a Dockerfile for build speed. Rules cite Docker's documentation (see Sources); the one borrowed pattern is marked *(practitioner)*. The goal: a change to one source file rebuilds only the layers that depend on it, never the dependency install.

## How the cache breaks

The builder reuses a layer when its instruction matches the cached one. For `COPY`, `ADD` and `RUN --mount=type=bind`, it also compares the metadata of the files involved; file modification times do not count. A `RUN` instruction is matched by its command string alone, so the builder never re-reads what the command would fetch. A build argument whose value changed causes a miss at its first use, not at its declaration, and every `RUN` after its `ARG` uses it implicitly, so those miss too. **Once one layer misses, every later instruction in that stage rebuilds.** Everything below follows from that last sentence.

## Dockerfile rules

1. **Order layers from least to most often changed:** base image and system packages, then dependency manifests and lockfiles, then the dependency install, then the source, then the build step.
2. **Copy only the manifests before the install.** Copy the source after it, never before:

   ```dockerfile
   # syntax=docker/dockerfile:1
   FROM node:24-slim
   WORKDIR /app
   COPY package.json package-lock.json ./
   RUN --mount=type=cache,target=/root/.npm npm ci
   COPY . .
   RUN npm run build
   ```

   The same split per ecosystem: Python `requirements.txt` (or `pyproject.toml` + `uv.lock`) before `pip install` / `uv sync`; Go `go.mod` + `go.sum` before `go mod download`; Ruby `Gemfile` + `Gemfile.lock` before `bundle install`; PHP `composer.json` + `composer.lock` before `composer install`; .NET the project files before `dotnet restore`.

   **Rust variant** *(practitioner)*: Cargo builds dependencies only as part of building a crate, so compile them against a stub first, then replace it with the real source:

   ```dockerfile
   COPY Cargo.toml Cargo.lock ./
   RUN mkdir src && echo 'fn main() {}' > src/main.rs && cargo build --release && rm -rf src
   COPY src ./src
   RUN touch src/main.rs && cargo build --release
   ```

   The `touch` makes Cargo rebuild the crate instead of keeping the stub binary. `cargo-chef` (free, open source) automates the same split for workspaces.
3. **Keep the build context small with `.dockerignore`:** `.git`, installed dependencies (`node_modules`, `.venv`, `target`), build output, logs, and local env files (`.env*`, which also keeps secrets out of the context). A file that is not in the context cannot invalidate a `COPY . .`. A `<name>.dockerignore` beside a `<name>` Dockerfile applies to that file only.
4. **Run `apt-get update` and `apt-get install` in one `RUN`**, ending with `rm -rf /var/lib/apt/lists/*`. An `apt-get update` alone in its own `RUN` stays cached while the install line changes, so the install reads stale package lists.
5. **Cache mounts speed up local and persistent builders, not GitHub-hosted runners.** `RUN --mount=type=cache,target=<the manager's cache dir> <install>` (npm `/root/.npm`, pip `/root/.cache/pip`, Go `/go/pkg/mod` and `/root/.cache/go-build`) keeps downloads between builds on the same builder, so a rebuilt install fetches only new packages. BuildKit does not save cache mounts in the GitHub Actions cache, so on a fresh runner they start empty: in CI, rule 2's layer order plus the CI cache below are what count. (`buildkit-cache-dance` can carry them over; propose it only if the install layer misses often anyway.) For apt, a cache mount also needs the base image's `/etc/apt/apt.conf.d/docker-clean` removed and the `rm -rf` of rule 4 dropped, as in the Dockerfile reference; on CI runners, rule 4 alone is enough.
6. **Put values that change every build after the install.** Declare a build argument such as a build date or commit SHA right before the instruction that uses it, never near the top of a stage. An `ARG` declared before the first `FROM` can change a stage's base image, but it does not reach the instructions after that `FROM` unless the stage declares it again. A per-commit `SOURCE_DATE_EPOCH` breaks the cache from `WORKDIR` on; use a fixed value unless the build needs provenance timestamps.
7. **Use multi-stage builds:** install and build in one stage, and copy only the artifact into the runtime stage. Independent stages build in parallel. A stage built `FROM` another stage carries its layers, so a source copy there still busts an install in the later stage.
8. **Pin the base image** to a tag, or a tag plus digest. A floating tag can change the first layer under you, and then everything rebuilds.

## CI: give the builder a cache

GitHub-hosted runners are fresh machines, so without an external cache every run rebuilds every layer, however well the Dockerfile is ordered. Use the GitHub Actions cache backend through `docker/build-push-action`. For the quality lane (checking that the image builds), build without pushing, so the job needs no registry login and no write permission:

```yaml
  image:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@v7
      - uses: docker/setup-buildx-action@v4
      - uses: docker/build-push-action@v7
        with:
          context: .
          push: false
          cache-from: type=gha,scope=app
          cache-to: ${{ github.event_name == 'push' && github.ref == format('refs/heads/{0}', github.event.repository.default_branch) && 'type=gha,mode=max,scope=app' || '' }}
```

- **Pull requests read the cache; only the default branch writes it.** A cache a pull request writes serves only that pull request ([Seed caches from the default branch](github-actions.md#seed-caches-from-the-default-branch)), so writing one per pull request with `mode=max` only fills the shared quota. The workflow must also run on pushes to the default branch, or nothing seeds the cache.
- **One `scope` per image.** The default scope is shared, so two images built in the same repository overwrite each other's cache.
- **`mode=max`** also exports the intermediate stages' layers. Without it, a multi-stage build caches only the final stage, and the dependency install in a builder stage rebuilds anyway.
- **It shares the free 10 GB Actions cache** with every other cache in the repository. Never raise the limit (see the cost rules in [github-actions.md](github-actions.md#who-pays)). If image caches evict the dependency caches, cache one image or drop `mode=max` for the smallest one.
- **A job that already pushes an image** (a release or deploy workflow) keeps its own login step, `permissions: packages: write` and tags: add only the `cache-from` / `cache-to` lines. Writing a publish workflow is a deploy pipeline, outside this skill. A registry image name must be lowercase, so a tag built from `${{ github.repository }}` breaks on a repository with capitals.
- Docker marks the `gha` backend experimental. The alternative, a registry cache (`type=registry,ref=…:buildcache`), needs a login and a write token; propose it only for a job that already pushes to a registry at no extra cost.
- Pin the actions the way the repository pins its other `uses:`.

## Audit check (read-only)

Run it when a repository has a Dockerfile, in the CI Speed Audit, or when asked to review a Dockerfile. List the files with `git ls-files | grep -i -E '(^|/)(dockerfile|containerfile)([.][^/]*)?$|[.](dockerfile|containerfile)$' | grep -v -i -E '[.](dockerignore|md)$'`, then **read each one in full**. Dockerfiles are short, and a line-by-line grep misses continuation lines, heredoc `RUN`s, lowercase instructions, the JSON form of `COPY` and stage boundaries. Walk it stage by stage:

1. Each `FROM` starts a stage. A stage built `FROM` an earlier stage's name inherits that stage's copies.
2. In each stage, note the first `COPY` / `ADD` of anything other than manifests and lockfiles. Skip `COPY --from=…` (it copies from another stage, not the context) and `ADD` of a URL.
3. Note every dependency install after it in the same stage: `npm ci` / `npm i(nstall)`, `pnpm i`, `yarn` (bare or `install`), `bun i`, `pip install`, `uv sync`, `poetry install`, `pipenv install`, `go mod download`, `bundle install`, `composer install`, `cargo build` / `fetch`, `dotnet restore`, `apt-get install`, `apk add`, including inside `\` continuations and heredocs.

Each problem is one named finding, citing `path:line`:

| Finding | Meaning | Fix |
|---|---|---|
| Copy before install | Step 2's copy comes before a step 3 install in the same stage or a stage built from it | Rule 2 (Rust: its variant) |
| No `.dockerignore` | None in the build context's root, and no `<name>.dockerignore` beside the Dockerfile | Rule 3 |
| Split apt | A `RUN` runs `apt-get update` with no `install` | Rule 4 |
| Per-build value above the install | An `ARG` or `ENV` holding a date, commit SHA, revision or build number, declared inside the stage above the install (not a constant such as `NODE_VERSION=24`, and not a global `ARG` before the first `FROM`) | Rule 6 |
| CI rebuilds every layer | A workflow runs `docker build`, `docker buildx build` or `docker/build-push-action` with no `cache-from` | The CI section above |

Expected exceptions: a script the install genuinely needs (copy that one file, not its folder), and a source copy in a stage the install's stage does not build from.

## Confirm the fix

With Docker available: build once with `docker build -t devops-pipeline-check:<stamp>-1 .`, change one source file (not a manifest), then rebuild with `docker build --progress=plain -t devops-pipeline-check:<stamp>-2 .` (`<stamp>`: this run's `YYYYMMDD-HHMM`). The install step must print `CACHED`. Then undo the edit and remove both images ([cleanup.md](cleanup.md)). In CI, the second run on the default branch, or a pull request opened after it, shows the install step as `CACHED` after importing the cache. Without Docker, report the change as **not verified**, never as verified.

## Sources

Fetched 2026-11-30.

- Optimize cache usage in builds: https://docs.docker.com/build/cache/optimize/
- Build cache invalidation: https://docs.docker.com/build/cache/invalidation/
- Building best practices: https://docs.docker.com/build/building/best-practices/
- Dockerfile reference (`ARG` and the cache, cache mounts for apt): https://docs.docker.com/reference/dockerfile/
- GitHub Actions cache backend: https://docs.docker.com/build/cache/backends/gha/
- Cache management with GitHub Actions (cache mounts are not kept): https://docs.docker.com/build/ci/github-actions/cache/
