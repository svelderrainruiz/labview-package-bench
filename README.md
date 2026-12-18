# LabVIEW Package Bench

A VS Code extension for building **VI packages** and **NI packages** from `.vipb` and `.pbs` build
specs, orchestrated across isolated LabVIEW environments. It is deliberately decoupled from
VI-history review tooling so package-building concerns evolve on their own.

> Status: Milestone 1. Right-click VI package builds via the JKI VIPM CLI are **verified end to
> end** on a native Windows host (LabVIEW 2026, 64-bit and 32-bit, + VIPM) and in the baked NI
> LabVIEW Linux container. The Docker Desktop **Windows** container path is wired and its image
> builds; in-container builds are still being hardened.

## Install

- **From a `.vsix`:** run `npm run package` to build `labview-package-bench-<version>.vsix`, then in
  VS Code run **Extensions: Install from VSIX…** (or `code --install-extension <file>.vsix`).
- A build environment is required to actually build packages — see **Requirements** below.

## What it does (Milestone 1)

- Adds a **Build Package** command to the editor and Explorer context menus for `.vipb`, `.pbs`,
  and `.nipb` files (and the Command Palette).
- Builds a **VI package** from a `.vipb` spec by invoking the JKI VIPM CLI.
- Builds an **NI package** from a `.pbs` NI Package Builder solution via the NI Package Builder CLI
  (`NipbCli`) on the native Windows host.
- Lets you pick the **build environment** per build, or pin one:
  - `native-windows` — runs the VIPM CLI directly on a Windows host. **Verified** on LabVIEW 2026 (64-bit and 32-bit) + VIPM.
  - `docker-linux` — runs the build inside the baked NI LabVIEW **Linux** container (works on Codespaces, Linux CI, and local Docker). Proven end-to-end.
  - `docker-windows` — runs the build inside a derived NI LabVIEW **Windows** container image (VIPM baked in).
- Streams build output to a dedicated **LabVIEW Package Bench** output channel.

NI package builds run from a `.pbs` NI Package Builder solution via the NI Package Builder CLI
(`NipbCli`) on the **`native-windows`** provider only — NI Package Builder is a Windows desktop tool
and is not in the container images. Set `labviewPackageBench.nipb.cliPath` if `NipbCli.exe` is not at
the default install path. `.nipb` is still accepted as a legacy alias for the spec name.

## Requirements

Choose a build environment:

- **`native-windows` (verified):** a Windows host with LabVIEW (e.g. 2026) and the JKI **VIPM CLI**
  installed. One-time setup:
  - Ensure `vipm` is on `PATH`, or set `labviewPackageBench.vipm.cliPath` to the full path — the
    default install location is `C:\Program Files\JKI\VI Package Manager\support\vipm.exe`.
  - Enable LabVIEW's VI Server so VIPM can drive the build: **Tools » Options » VI Server** → add
    `*` to **Exported VIs** (Allow Access) and `localhost` to **Machine Access** (Allow Access).
  - The `.vipb` must live inside a git repository (VIPM checks the repo before building).
  - Run VS Code **elevated (Run as administrator)** so VIPM runs at the same privilege as LabVIEW
    and can persist that VI Server configuration under `C:\Program Files`. Without matching
    elevation, VIPM fails with a VI Server "Exported VIs / Machine Access" error.
  - Long builds are covered automatically: native VI builds run VIPM with a 600 s liveliness
    timeout (`VIPM_DESKTOP_LIVELINESS_TIMEOUT`) so a long, silent mass-compile is not aborted by
    VIPM's short default watchdog while the `.vip` is still being produced.
- **`docker-linux` (recommended, proven):** Docker plus the baked NI LabVIEW Linux image
  (`npm run image:build:linux`). Works on Codespaces, Linux CI, and local Docker. VIPM Community
  Edition requires the `.vipb` to live inside a **public git repository**.
- **`docker-windows`:** Docker Desktop in Windows-containers mode plus the derived LabVIEW + VIPM
  Windows image (`npm run image:build:windows`). Requires a VIPM Pro serial for in-container
  activation.

The extension's command construction is unit-tested on Linux; execution needs the chosen runtime.

## Settings

| Setting | Default | Purpose |
| --- | --- | --- |
| `labviewPackageBench.defaultProvider` | `ask` | `ask`, `docker-linux`, `native-windows`, or `docker-windows`. |
| `labviewPackageBench.labview.version` | `2026` | LabVIEW version year (`--labview-version`). |
| `labviewPackageBench.labview.bitness` | `64` | LabVIEW bitness (`--labview-bitness`). |
| `labviewPackageBench.vipm.cliPath` | `vipm` | Path to the VIPM CLI executable (native providers). On Windows, `vipm` resolves on `PATH`; otherwise set the full path (default install: `C:\Program Files\JKI\VI Package Manager\support\vipm.exe`). |
| `labviewPackageBench.vipm.buildArgs` | `["build", "${specPath}", "--labview-version", "${labviewVersion}", "--labview-bitness", "${labviewBitness}", "--show-progress", "--verbose"]` | VIPM CLI argument template; `${specPath}`, `${labviewVersion}`, `${labviewBitness}` are substituted. |
| `labviewPackageBench.vipm.overwriteExisting` | `false` | When a native VI build fails because the package already exists in the build output location (VIPM has no overwrite flag), delete that `.vip` — found by walking from the build spec up to the repository root — and rebuild once. Off by default because it deletes a build artifact on disk. |
| `labviewPackageBench.linuxContainer.image` | `labview-package-bench-linux:latest` | NI LabVIEW Linux image (VIPM baked in) used by `docker-linux`. |
| `labviewPackageBench.linuxContainer.cacheVolume` | `labview-package-bench-vipm-cache` | Docker volume for the VIPM package cache (faster repeat `refresh`); empty to disable. |
| `labviewPackageBench.docker.image` | `labview-package-bench-windows:latest` | Windows container image used by `docker-windows`. |
| `labviewPackageBench.docker.containerWorkdir` | `C:\work` | In-container mount/working directory (Windows). |
| `labviewPackageBench.docker.dns` | `` | Optional DNS server for the `docker-windows` container (e.g. `8.8.8.8`). Set it when the Docker NAT DNS cannot resolve, which otherwise breaks VIPM Pro online activation in the container. |

> The default `vipm.buildArgs` match the JKI VIPM CLI 2026.3 (`vipm build <spec> --labview-version
> <year> --labview-bitness <32\|64> --show-progress --verbose`). Adjust them if your installed VIPM
> CLI differs.

## Build a VI package with the Linux container

```bash
npm run image:build:linux   # bake the NI LabVIEW + VIPM image (one time)
```

Then right-click a `.vipb` inside a **public git repo** and choose **Build Package → Docker Linux
container**. The baked image (see [`docker/`](docker/Dockerfile)) installs VIPM, brings up a
headless display and LabVIEW, runs `vipm refresh` to register LabVIEW, and builds the `.vip` at the
repository root. This path is verified end-to-end (it builds the reference
[VIT-Super-Network-Streams](https://github.com/svelderrainruiz/VIT-Super-Network-Streams) `.vipb`).

## Build a VI package on a native Windows host

With LabVIEW + VIPM installed and the one-time setup from **Requirements** above, set
`labviewPackageBench.defaultProvider` to `native-windows`, then right-click a **named** `.vipb`
(e.g. `Foo.vipb`, not a bare `.vipb`) inside a git repo and choose **Build Package**. The provider
runs the VIPM CLI directly, with the spec's directory as the working directory:

```powershell
vipm build <Foo>.vipb --labview-version 2026 --labview-bitness 64 --show-progress --verbose
```

Verified end-to-end on LabVIEW 2026 (64-bit and 32-bit) + VIPM 2026.3, producing a `.vip` at the
location the spec defines. No `vipm refresh` is needed on a host whose LabVIEW is already registered.

## Build a VI package with the Windows container

```powershell
npm run image:build:windows   # derive the LabVIEW + VIPM Windows image (one time)
```

This downloads the VIPM installer and builds `labview-package-bench-windows:latest` from NI's
official LabVIEW **Windows** image (see [`docker/windows/`](docker/windows/Dockerfile)). VIPM Pro
activation is required inside the container: copy [`docker/windows/.env.example`](docker/windows/.env.example)
to `docker/windows/.env` and fill in your serial, or set `VIPM_SERIAL_NUMBER` / `VIPM_FULL_NAME` /
`VIPM_EMAIL` in the environment VS Code runs in — the provider forwards them **by name only**, so the
serial never appears on a command line. If the Docker NAT DNS cannot resolve (which breaks
activation), set `labviewPackageBench.docker.dns` (e.g. `8.8.8.8`). The container's baked wrapper
activates VIPM Pro, runs `vipm refresh`, warms LabVIEW headless (`LabVIEW.exe --headless`, waiting
for its VI Server port), then runs the build.

> **Status:** the image build, VIPM Pro activation, `vipm refresh`, and the headless LabVIEW
> launch + VI Server connection are all verified, and VIPM **starts** the build inside the
> container. The `vipm build` (`vipb_build`) step then makes no progress — reproduced even with a
> source mass-compiled to the container's LabVIEW 2026, so it is **not** the version-mismatch
> recompile but the in-container VIPM build step itself, which upstream VIPM still lists as
> maturing for Windows containers. Use **`native-windows`** for a verified `.vip` today. Also note
> NI's base image ships only **64-bit** LabVIEW. 32-bit LabVIEW can be installed from NI's public
> Community x86 ISO, and the build wrapper seeds a VI Server `.ini` on a port distinct from the
> 64-bit LabVIEW's (3363) so the freshly-installed 32-bit LabVIEW comes up headless — but the
> container install stays **reboot-pending** and VIPM does not discover it (`2026 (32-bit) not
> found`). Finalizing needs a reboot the container can't perform (which is why NI bakes LabVIEW into
> their images), so `--labview-bitness 32` needs a base image that already includes 32-bit LabVIEW.
> Host 32-bit builds are verified.

### Preparing a 32-bit-capable container image

NI's LabVIEW Windows image includes only 64-bit LabVIEW. To build `--labview-bitness 32` in a
container, start from a base image that already includes **32-bit LabVIEW** (e.g. one produced by
NI's LabVIEW container-image pipeline), pass it via `--build-arg LABVIEW_IMAGE=...` when running
`npm run image:build:windows`, and set `labviewPackageBench.docker.image` to the result. Installing
32-bit LabVIEW at container-build time from the public Community x86 ISO places the files but leaves
the install **reboot-pending**, so VIPM does not discover it (a reboot the container can't perform is
required to finalize it) — which is why baking 32-bit LabVIEW into the base image is the supported
route.

## Publish a release (GitHub Actions)

Three workflow files under [`.github/workflows/`](.github/workflows/) cover publication; none creates, signs or
pushes a tag (the owner signs the tag with his SSH key), and each writes only on an explicit dispatch.

| File | Runs when | What it does |
| --- | --- | --- |
| `release.yml` (workflow `release`) | Dispatch with an `action`, and on a pull request that changes one of its own files | `candidate`: checks the branch (`npm ci`, `npm run check`, `npm test`), packages the extension (`vsce package --no-dependencies`; the package declares no runtime dependency) at the named commit, and offers the `.vsix` and `SHA256SUMS` as the artifact `package`. `draft`: the same package, then a draft release with the two assets. `publish`: checks the draft's asset against a package built again at the released commit, then publishes the draft. On a pull request only the candidate job and a YAML parse of the three files run. |
| `release-verify.yml` (workflow `release verify`) | A release is published, or dispatch with a tag | Reads the published release: the tag's SSH signature (the repository variable `RELEASE_SIGNERS` holds the signer's allowed-signers line), a published immutable release with two assets, the `.vsix` against its `SHA256SUMS` line, the publisher, id and version of the manifest against `package.json` at the tag's commit, and no source, test, container or repository file in the package. Read-only. |
| `vip-distribution.yml` (reusable, `workflow_call`) | Called by a workflow of a repository that carries a `.vipb` or `.pbs` build spec | Builds the VI package (`.vip`) or NI package (`.nipkg`) with the VIPM CLI on a runner named by its labels (default: a self-hosted Windows runner with LabVIEW and VIPM, the `native-windows` route above), and offers the package, its bill of materials (a VI package only; the section below) and `SHA256SUMS` as the artifact `vip`. VIPM Pro is activated only when the caller passes `VIPM_SERIAL_NUMBER`, `VIPM_FULL_NAME` and `VIPM_EMAIL`; otherwise VIPM Community Edition builds, which requires the build spec to be in a public git repository. |

A repository that carries a `.vipb` calls the reusable workflow from its own release workflow:

```yaml
jobs:
  vip:
    uses: svelderrainruiz/labview-package-bench/.github/workflows/vip-distribution.yml@main
    with:
      ref: ${{ github.ref_name }}
      spec: src/my-library.vipb
```

**Status:** written, not yet run in this repository. This repository carries no `.vipb` (it is the extension that
builds packages elsewhere), so `vip-distribution.yml` has no caller here and no `.vip` has been built by a workflow;
a `.vip` build in GitHub's hosted Linux container failed in the owner's reference repository, so the reusable workflow
waits for a self-hosted Windows runner with LabVIEW and VIPM (the labels above). No dispatch of `release` or
`release verify` has been run in this repository; the proof of the files today is the pull-request run (the
candidate job and the YAML parse of the three files) and a run of the package check's commands on a
package built on a workstation (its entries listed, the manifest equal to `package.json`, `SHA256SUMS` verified).
The package is built with `--no-dependencies` because the listing of npm that `vsce` otherwise uses
came back empty on a workstation whose path holds a folder that npm masks; two builds of one
commit differ in their bytes and agree in their entries (CRC-32 and name), which the publish
job compares.

## SBOM report of a VI package (CycloneDX)

A VI package built by `vip-distribution.yml` is delivered with its bill of materials, a CycloneDX 1.5 JSON document
(`<package name>-<version>.cdx.json`, named after the built `.vip`), written by
[`.github/scripts/sbom-report.py`](.github/scripts/sbom-report.py) (Python 3, standard library only):

- `read-vip <package>.vip` reads the `spec` entry of the built package: its name, its version and the packages it
  requires (the `Requires` line of the spec).
- `build --vip <package>.vip --inventory <inventory.json> [--vipb <spec>] [--revision <sha>] [--repo <url>] [--vipm-version <version>] --output <file>`
  writes the document: the package is the root component (`pkg:vipm/<name>@<version>`, the SHA-256 of the `.vip`, the
  build spec, the target, the checked-out revision and the repository as its properties and its `vcs` reference); each
  package it requires is a component, found by name in the inventory `vipm list --installed --labview-version <year> --json`
  writes for the runner (`pkg:vipm/<name>@<installed version>`, the display name and the source `installed-inventory`);
  the dependency graph joins the root to each required package. A required package that the inventory does not list
  ends the build with exit 1 and its name; nothing is written.
- `check <file>` checks the document against its contract (CycloneDX, version 1.5, a `urn:uuid` serial number, a root
  component whose bom-ref is its purl, every component's bom-ref its purl, unique bom-refs, SHA-256 digests of 64 hex
  characters, every reference of the graph a component of the document, the root reaching the required packages and
  nothing else) and ends with exit 0, or 1 with the failed rules named.

The inventory is that of the runner's LabVIEW version of the build, so the document names the packages the package
was built against, not the packages of a developer's machine. The contract of the document (the root component per
built package, the required packages as components matched by name from the VIPM inventory, the purls `pkg:vipm/…`,
the graph root to component) follows the artifact contract of
[VITechnologies/SandboxSBOMReporting](https://github.com/VITechnologies/SandboxSBOMReporting) (BSD-3-Clause); the
script is written for this repository in Python and shares no code with it. The tests are
`tests/python/test_sbom_report.py` (`python -m unittest discover -s tests/python -p "test_*.py"`: a package built
with a spec in a temporary folder, the round trip build and check, a required package missing from the inventory, a
reference outside the document).

**Status:** measured on a workstation with VIPM 2026.3.2 Professional and LabVIEW 2026, not yet run by a workflow.
`vipm list --installed --labview-version 2026 --json` answered 132 installed packages (26944 bytes, 2 s); for a
package of the VIPM cache with one required package the document was 2388 bytes and the build, the check and the
inventory together took 0.8 s (exit 0); a package whose required package was removed from the inventory was refused
with its name (exit 1). No self-hosted Windows runner is registered for this repository yet, so no package has been
built and reported by `vip-distribution.yml` on GitHub; the `.vipb` route of the reusable workflow is the one that
produces the document. An NI package (`.pbs`) gets no document from this workflow. The CLI command `vipm sbom`
(CycloneDX or SPDX) is the alternative for a manifest (`vipm.toml`), a `.vipc` or a `.lvproj`; it takes no `.vipb`
and no built `.vip`, which is why the workflow reads the built package instead.

## Development

```bash
npm ci
npm run check   # type-check
npm test        # unit tests + coverage
npm run compile # emit ./out
```

The unit suite is deterministic and separator-agnostic (it never spawns a real build). To verify a
provider end-to-end against real LabVIEW + VIPM, run the opt-in integration harness:

```powershell
$env:LVPB_INTEGRATION = '1'
$env:LVPB_SPEC = 'C:\path\to\Foo.vipb'   # a named .vipb in a git repo
$env:LVPB_PROVIDER = 'native-windows'    # or docker-windows
npm run test:integration
```

It builds through the real provider invocation + process runner and asserts a `.vip` is produced.

Governance tooling (agent fleet, audits):

```bash
npm run fleet:generate     # regenerate agent dialects from .github/agent-fleet/
npm run fleet:check        # fail on drift
npm run customization:audit
```

See [CONTRIBUTING.md](CONTRIBUTING.md) and [AGENTS.md](AGENTS.md).
