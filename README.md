# build-zstd

Builds the [Zstandard (zstd)](https://github.com/meta/zstd) shared library for Linux, macOS and Windows on x64 and arm64, and publishes the libraries as GitHub releases.

The libraries are meant for consumers that load them at run time, such as .NET P/Invoke. No headers or import libraries are shipped.

## Release assets

Each release `vX.Y.Z` contains one archive per platform (RID) and a checksum file:

| Asset | Contents |
|-------|----------|
| `zstd-vX.Y.Z-linux-x64.tar.gz` | `libzstd.so`, `LICENSE` |
| `zstd-vX.Y.Z-linux-arm64.tar.gz` | `libzstd.so`, `LICENSE` |
| `zstd-vX.Y.Z-osx-x64.tar.gz` | `libzstd.dylib`, `LICENSE` |
| `zstd-vX.Y.Z-osx-arm64.tar.gz` | `libzstd.dylib`, `LICENSE` |
| `zstd-vX.Y.Z-win-x64.zip` | `zstd.dll`, `zstd.pdb`, `LICENSE` |
| `zstd-vX.Y.Z-win-arm64.zip` | `zstd.dll`, `zstd.pdb`, `LICENSE` |
| `SHA256SUMS` | SHA-256 checksums of the archives |

`LICENSE` is the zstd license from the upstream tag. All libraries are built with multithreading support.

Releases made before this layout (up to v1.5.7) shipped bare `libzstd.so`, `libzstd.dylib` and `zstd.dll` files instead of archives.

## Platforms and compatibility

| RID | Built on | Runs on |
|-----|----------|---------|
| `linux-x64` | `ubuntu-22.04` | glibc 2.34 or newer |
| `linux-arm64` | `ubuntu-22.04-arm` | glibc 2.34 or newer |
| `osx-x64` | `macos-15-intel` | macOS 15.0 or newer |
| `osx-arm64` | `macos-15` | macOS 15.0 or newer |
| `win-x64` | `windows-2022` | Windows x64; no VC++ redistributable needed |
| `win-arm64` | `windows-11-arm` | Windows on Arm64; no VC++ redistributable needed |

Each platform is built on the oldest available GitHub-hosted runner, which keeps the glibc and macOS requirements as low as possible. The workflow checks these floors on every build: a Linux build fails if the library needs a newer glibc than the table says, and each run's summary prints the minimum macOS version.

The Linux libraries need glibc, so they don't load on musl-based distributions such as Alpine.

### Linux

The library is built with upstream's Makefile (`make -C lib libzstd`) and these flags:

- `-O3`, the same optimization level upstream uses by default.
- `-Wl,-Bsymbolic`: calls between functions inside the library always go to the library's own functions, even if another loaded library exports a function with the same name.
- `-Wl,-z,relro,-z,now` (*full RELRO*): the dynamic linker resolves all of the library's imported functions when the library is loaded, and then makes the table of resolved addresses (the GOT) read-only. An attacker who can write to memory can no longer redirect calls by overwriting that table. Loading takes slightly longer because nothing is resolved lazily, and a missing symbol makes loading fail instead of crashing later at the first call.

The SONAME is `libzstd.so.1`.

### macOS

The library is built with upstream's Makefile. Its install name is `@rpath/libzstd.dylib` rather than upstream's absolute `/usr/local/lib/libzstd.1.dylib`, so it can be linked against from any location. The dylib has an ad-hoc code signature only. It isn't signed with a Developer ID or notarized.

### Windows

The DLL is built by [vcpkg](https://vcpkg.io/), because the vcpkg `zstd` port applies a few patches that this repository doesn't want to maintain. The workflow pins the port to the version being released, so a release can only be built after the vcpkg port has caught up with upstream.

The overlay triplets in [`triplets/`](triplets) build a release-only DLL against the static C runtime (`/MT`). The workflow fails if `zstd.dll` imports the dynamic CRT. The PDB is shipped next to the DLL.

## Verifying a download

```sh
sha256sum --check --ignore-missing SHA256SUMS
gh attestation verify zstd-v1.6.0-linux-x64.tar.gz --repo 0xfeeddeadbeef/build-zstd
```

Every archive has a [build provenance attestation](https://docs.github.com/en/actions/security-for-github-actions/using-artifact-attestations) that ties it to the workflow run that built it. When the `VT_API_KEY` secret is set, the release notes also link VirusTotal reports for every archive.

## Making a release

1. Check that upstream has published the tag, for example `v1.6.0`, and that the [vcpkg `zstd` port](https://github.com/microsoft/vcpkg/tree/master/ports/zstd) has the same version.
2. Push a tag with **exactly** the upstream tag name:

   ```sh
   git tag v1.6.0
   git push origin v1.6.0
   ```

3. The [Build workflow](.github/workflows/build.yml) builds and tests all platforms, packages the archives, scans them with VirusTotal, attests them, and publishes a pre-release. Nothing is published unless every platform succeeds.

If vcpkg hasn't caught up yet, the Windows builds fail with "vcpkg has no zstd X.Y.Z port yet". Once the port is available, re-run the failed run. If the run is more than 30 days old, run the workflow manually instead (see below).

To turn a pre-release into a regular release, edit it on GitHub, or delete it and run the workflow manually with **prerelease** unchecked.

### Running the workflow manually

On the **Actions → Build → Run workflow** page, or with the GitHub CLI:

```sh
# Dry run: build, test and package, but don't publish anything.
gh workflow run build.yml -f version=v1.6.0

# Publish a release for an existing tag.
gh workflow run build.yml -f version=v1.6.0 -f publish=true -f prerelease=false
```

The archives of a dry run are available as the `dist` artifact of the run.

Publishing requires the tag to exist in this repository and fails if a release for it already exists.

The workflow also runs a dry run of the latest upstream release on the first day of every month. This way, a retired runner image or a broken toolchain shows up as a failed run before the next release.

### Repository settings

- `VT_API_KEY` secret: a [VirusTotal API key](https://docs.virustotal.com/docs/please-give-me-an-api-key). If it's missing, releases are published without VirusTotal reports and the run shows a warning.
- No other secrets are needed. Releases are created with the workflow's own `GITHUB_TOKEN`, and each job requests only the permissions it needs.

## Building the Windows DLL locally

From a Visual Studio developer prompt, with `VCPKG_ROOT` pointing to a vcpkg checkout:

```powershell
cmake --preset vcpkg -DCMAKE_BUILD_TYPE=Release
cmake --build build
.\build\ZstdCMake.exe
```

The preset uses the `x64-windows-static-crt` triplet. Add `-DVCPKG_TARGET_TRIPLET=arm64-windows-static-crt` to build for Arm64. The zstd version comes from the baseline in [`vcpkg-configuration.json`](vcpkg-configuration.json); CI overrides it with the released version.

## Maintenance

- Dependabot keeps the GitHub Actions up to date. All actions are pinned to commit SHAs, and new versions are only proposed two days after they're published.
- GitHub retires runner images regularly. `ubuntu-22.04` and `ubuntu-22.04-arm` are retired on **April 17, 2027**, and macOS 15 deprecation starts on August 2, 2027. When you move to newer runners, update the matrix in the workflow and the compatibility table above. For Linux, also update the `glibc` floor in the matrix if the build reports a higher requirement.

## License

The zstd libraries are dual-licensed under the BSD license (see [`License.txt`](License.txt)) and GPLv2. Each release archive includes the upstream `LICENSE` file.
