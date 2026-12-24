# Development and verification

## Install prerequisites

1. On Windows enable virtualization, run `wsl --install -d Ubuntu` in an elevated PowerShell window and restart if prompted. Install [Docker Desktop](https://docs.docker.com/desktop/setup/install/windows-install/), enable its WSL2 engine and [Ubuntu integration](https://docs.docker.com/desktop/features/wsl/), then start Docker Desktop. On native Ubuntu use [Docker Engine and the Compose plugin](https://docs.docker.com/engine/install/ubuntu/).
2. Work in the Linux filesystem, for example `~/projects/local-rag`. Run the commands below as your Linux user with Docker access. Use Linux rather than Windows executables for the development tools.
3. Install [Go Task](https://taskfile.dev/docs/installation) and [uv](https://docs.astral.sh/uv/getting-started/installation/). The following commands download installers for review before execution.

```bash
sudo apt update
sudo apt install -y curl openssl ca-certificates
mkdir -p "$HOME/.local/bin"
curl -fsSL https://taskfile.dev/install.sh -o /tmp/install-task.sh
curl -fsSL https://astral.sh/uv/install.sh -o /tmp/install-uv.sh
less /tmp/install-task.sh
less /tmp/install-uv.sh
sh /tmp/install-task.sh -b "$HOME/.local/bin"
sh /tmp/install-uv.sh
export PATH="$HOME/.local/bin:$PATH"
```

Run [the initial setup](../README.md#getting-started) before starting development. It installs pinned Python interpreters, syncs dependencies, downloads the default models and builds the Docker images.

## Local checks

Each Python service pins its interpreter in `.python-version` and dependencies in `uv.lock`. The [runtime Dockerfile](../apps/runtime.Dockerfile) specifies the uv version. For local frontend work, use npm and the Node.js version from the [API Dockerfile](../apps/rag-api/Dockerfile).

From the repository root, run the following after pulling dependency changes.

```bash
task deps:sync
task lint
task test
```

`task deps:sync` runs `task python:install` automatically. Use `task deps:lock` to update both lockfiles deliberately. To test one Python service, run `uv run pytest` or `uv run ruff check .` in `apps/rag-api` or `apps/ingest`. Use `task format` to apply formatting.

## Integration tests

Rebuild after source changes. The integration suite starts existing images with `--no-build`.

```bash
task build
(cd apps/rag-api/frontend && npx playwright install chromium)
task integration
```

The suite runs browser, inference and backup recovery tests in a separate Compose project. It uses its own database, document volume, credentials, control directory and loopback port (default `18081`, configurable with `TEST_PORT`). It shares the model cache and downloads the alternative models. Cleanup removes the test volumes but leaves test backups on disk.

## Check the running app

Run `task up` to apply rebuilt images. With default retrieval settings and TXT uploads enabled, run `task smoke-test`. This creates a temporary document and conversation on the running instance and removes them after the check. If you changed the admin password, [set RAG_PASSWORD](configuration.md#authenticated-commands) first.

## Continuous integration

[CI](../.github/workflows/ci.yml) checks Conventional Commits, Python and frontend linting, both pytest suites, the frontend production build, Compose configuration and the API and worker images. Trivy blocks releases on fixable high or critical vulnerabilities in production dependencies. Full inference and browser tests run separately with `task integration`.

[Dependabot](../.github/dependabot.yml) checks GitHub Actions, uv, npm, Dockerfiles and Compose weekly. Review and merge its pull requests through the usual CI checks.

## Automated releases

After a successful push to the default branch, [Commitizen](../.cz.toml) reads the commits since the last release. A `fix:` triggers a patch, a `feat:` triggers a minor release and a breaking change triggers a major release. Documentation-only changes skip publication. Use a Conventional Commit title when squash-merging a pull request.

The workflow updates both Python service versions and lockfiles, generates `CHANGELOG.md` and pushes the release commit and annotated tag together. The [release job](../.github/workflows/create-release.yml) builds from that tag, publishes versioned `rag-api` and `ingest` images to GHCR and attaches a source archive and SHA-256 checksum to the GitHub release. Model weights are downloaded during setup.

The workflow uses the built-in GitHub token. Repository rules must allow Actions to push the release commit and tag, create releases and publish packages. A manual CI run on a branch validates the code without bumping the version.

To retry a failed publication after a workflow change, open **Actions → Create release → Run workflow** on the default branch. Enter the existing tag, such as `v1.1.0`. The workflow uses the current build script with the tagged source and checks that the tagged commit is in the default branch history. For an existing GHCR package, check **Package settings → Manage Actions access** and grant this repository **Write** access if needed.
