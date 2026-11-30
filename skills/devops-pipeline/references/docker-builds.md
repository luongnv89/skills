# Docker image builds: layer caching

Read this when a workflow builds a container image, or when the CI Speed Audit finds a `Dockerfile`. Each rule below comes from Docker's own documentation (see Sources). The goal: a change to one source file rebuilds only the layers that depend on it, never the dependency install.

## How the cache breaks

The builder reuses a layer when its instruction matches the cached one. For `COPY`, `ADD` and `RUN --mount=type=bind`, it also compares the metadata of the files involved; file modification times do not count. A `RUN` instruction is matched by its command string alone, so the builder never re-reads what the command would fetch. A changed build argument invalidates the instructions that follow it. **Once one layer misses, every later instruction rebuilds.** Everything below follows from that last sentence.

## Dockerfile rules

1. **Order layers from least to most often changed:** base image and system packages, then dependency manifests and lockfiles, then the dependency install, then the source, then the build step.
2. **Copy only the manifests before the install.** Copy the whole context after it, never before:

   ```dockerfile
   # syntax=docker/dockerfile:1
   FROM node:24-slim
   WORKDIR /app
   COPY package.json package-lock.json ./
   RUN --mount=type=cache,target=/root/.npm npm ci
   COPY . .
   RUN npm run build
   ```

   The same split per ecosystem: Python `requirements.txt` (or `pyproject.toml` + `uv.lock`) before `pip install` / `uv sync`; Go `go.mod` + `go.sum` before `go mod download`; Ruby `Gemfile` + `Gemfile.lock` before `bundle install`; PHP `composer.json` + `composer.lock` before `composer install`. Cargo cannot install dependencies without the crate's source, so for Rust use cache mounts on the registry and `target` directories (rule 5) instead of a manifest-only copy.
3. **Keep the build context small with `.dockerignore`:** `.git`, installed dependencies (`node_modules`, `.venv`, `target`), build output, logs, and local env files (`.env*`, which also keeps secrets out of the context). A file that is not in the context cannot invalidate a `COPY . .`.
4. **Run `apt-get update` and `apt-get install` in one `RUN`**, ending with `rm -rf /var/lib/apt/lists/*`. An `apt-get update` alone in its own `RUN` stays cached while the install line changes, so the install reads stale package lists.
5. **Use BuildKit cache mounts for package managers:** `RUN --mount=type=cache,target=<the manager's cache dir> <install>` (npm `/root/.npm`, pip `/root/.cache/pip`, Go `/go/pkg/mod` and `/root/.cache/go-build`). When the layer does rebuild, only new or changed packages download. apt's mounts need `sharing=locked`. The `# syntax=docker/dockerfile:1` line enables them.
6. **Put values that change every build after the install.** Declare a build argument such as a build date, commit SHA or version right before the instruction that uses it, never near the top. A per-commit `SOURCE_DATE_EPOCH` breaks the cache from `WORKDIR` on; use a fixed value unless the build needs provenance timestamps.
7. **Use multi-stage builds:** install and build in one stage, and copy only the artifact into the runtime stage. Independent stages build in parallel.
8. **Pin the base image** to a tag, or a tag plus digest. A floating tag can change the first layer under you, and then everything rebuilds.

## CI: give the builder a cache

GitHub-hosted runners are fresh machines, so without an external cache every run rebuilds every layer, however well the Dockerfile is ordered. Use the GitHub Actions cache backend through `docker/build-push-action`:

```yaml
      - uses: docker/setup-buildx-action@v4
      - uses: docker/build-push-action@v7
        with:
          context: .
          push: ${{ github.event_name != 'pull_request' }}
          tags: ghcr.io/${{ github.repository }}:${{ github.sha }}
          cache-from: type=gha,scope=app
          cache-to: type=gha,mode=max,scope=app
```

- **One `scope` per image.** The default scope is shared, so two images built in the same repository overwrite each other's cache.
- **`mode=max`** also exports the builder stage's layers. Without it, a multi-stage build caches only the final stage, and the dependency install rebuilds anyway.
- **It shares the free 10 GB Actions cache** with every other cache in the repository. Never raise the limit (see the cost rules in [github-actions.md](github-actions.md#who-pays)). If image caches evict the dependency caches, cache one image or drop `mode=max` for the smallest one.
- **Seed from the default branch,** like every other cache: a cache a pull request writes serves only that pull request ([Seed caches from the default branch](github-actions.md#seed-caches-from-the-default-branch)). A build job on default-branch pushes writes the cache that new pull requests read.
- Docker marks the `gha` backend experimental. The alternative, a registry cache (`type=registry,ref=…:buildcache`), stores the cache as an image in a registry. Propose it only when the repository already pushes images to a registry at no extra cost.
- Pin the two Docker actions the way the repository pins its other `uses:`.

## Audit check (read-only)

Run it when a repository has a Dockerfile, in the CI Speed Audit or when asked to review a Dockerfile. List the files with `git ls-files -- '*Dockerfile*' '*.dockerfile'`, then find the first whole-context copy and the first dependency install in each:

```bash
f=Dockerfile   # each file from the list above
grep -n -E '^[[:space:]]*(COPY|ADD)([[:space:]]+--[^[:space:]]+)*[[:space:]]+\./?[[:space:]]' "$f" | head -1
grep -n -E '^[[:space:]]*RUN .*(npm (ci|install)|pnpm (i|install)|yarn( install)?($|[[:space:]])|pip3? install|uv sync|poetry install|go mod download|bundle install|composer install|cargo (build|fetch))' "$f" | head -1
```

Each of these is one named finding, citing `path:line`:

| Finding | Detected by | Fix |
|---|---|---|
| Dependency install rebuilds on every source change | A `COPY .` / `ADD .` line above the first install line | Rule 2 |
| No `.dockerignore` | None in the build context's root | Rule 3 |
| Stale apt package lists | `RUN apt-get update` with no `install` in the same `RUN` | Rule 4 |
| A per-build value invalidates the install | An `ARG` or `ENV` holding a date, SHA or version above the install line | Rule 6 |
| CI rebuilds every layer | A workflow that runs `docker build` or `docker/build-push-action` with no `cache-from` | The CI section above |

The grep is a heuristic. Read each match before reporting it: an install inside a later build stage, or a `COPY . .` that only feeds the build stage, is fine.

## Confirm the fix

With Docker available: build once, change one source file (not a manifest), then rebuild with `docker build --progress=plain .`. The install step must print `CACHED`. In CI, the second run's build log shows the install step as `CACHED` after importing the cache. Without Docker, report the change as **not verified**, never as verified.

## Sources

Fetched 2026-11-30.

- Optimize cache usage in builds: https://docs.docker.com/build/cache/optimize/
- Build cache invalidation: https://docs.docker.com/build/cache/invalidation/
- Building best practices: https://docs.docker.com/build/building/best-practices/
- GitHub Actions cache backend: https://docs.docker.com/build/cache/backends/gha/
