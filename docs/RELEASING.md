# Building and releasing

PyInstaller bundles Python and every library into a folder, so users don't need to install
Python or a database. It **must run on the target OS**: build the Windows package on Windows
and the Mac package on a Mac (or let GitHub Actions do both for free on a public repository).

## Windows (local)

```powershell
.\scripts\setup_dev.ps1
.\scripts\build_windows.ps1
```

Output:
- `dist\FairwayAnalytics\FairwayAnalytics.exe` plus its `_internal\` folder (keep them together)
- `release\FairwayAnalytics-<version>-windows.zip` to upload to GitHub

**Automated smoke test of the packaged app** (uses a throwaway data folder and SYNTHETIC data):

```powershell
$env:FAIRWAY_DATA_DIR = "$env:TEMP\fa-selftest"; New-Item -ItemType Directory -Force $env:FAIRWAY_DATA_DIR
$p = Start-Process dist\FairwayAnalytics\FairwayAnalytics.exe -ArgumentList --self-test -PassThru -Wait
$p.ExitCode            # 0 = loaded data, rendered every page and chart, exported Excel
Get-Content "$env:FAIRWAY_DATA_DIR\fairway_analytics.log"
```

**Then test by hand before publishing.** Copy the zip to another folder (ideally another PC without Python),
extract it, launch it, load sample data, import the template, add/edit/delete a round, close
and reopen.

## macOS (local, on a Mac)

```bash
./scripts/build_macos.sh
```

Output: `dist/Fairway Analytics.app` and `release/FairwayAnalytics-<version>-macos.zip`. The app
is unsigned, so the first launch needs right-click → **Open**. (Apple notarisation requires a
paid developer account and is optional.)

## Automated builds with GitHub Actions

`.github/workflows/release.yml` builds Windows and macOS packages whenever a version tag is pushed,
and attaches them to a draft GitHub Release:

```bash
# 1. bump __version__ in src/fairway_analytics/__init__.py and pyproject.toml, commit
git tag v1.0.0
git push origin v1.0.0
# 2. open the repo's Releases page, review the draft, write notes, Publish
```

`.github/workflows/tests.yml` runs the test suite on Windows, macOS and Linux for every push and
pull request. GitHub Actions is free for public repositories.

## Manual GitHub release

1. Repository → **Releases** → **Draft a new release**.
2. Choose a tag such as `v1.0.0`, title "Fairway Analytics 1.0.0".
3. Drag in `FairwayAnalytics-1.0.0-windows.zip` (and the macOS zip if built).
4. Paste short notes, for example *"Download the Windows zip, extract it, double-click
   FairwayAnalytics.exe. Click More info → Run anyway if Windows warns you."*
5. **Publish release**.

## Notes and known platform issues

- **Unsigned app warnings.** Windows SmartScreen and macOS Gatekeeper warn about unsigned apps.
  Code-signing certificates cost money, so this free project documents the "Run anyway" / "Open"
  steps instead.
- **Windows Smart App Control.** PCs with Smart App Control *enforced* may block unsigned
  executables entirely. Workarounds: run from source, or sign the build.
- **Antivirus false positives.** One-folder mode (used here) triggers far fewer than one-file mode.
- **Size.** Qt, pandas and Matplotlib are large. The spec excludes unused Qt modules.
- **Optional installer.** [Inno Setup](https://jrsoftware.org/isinfo.php) (free) can wrap
  `dist\FairwayAnalytics` into a `Setup.exe` with Start-menu shortcuts if you want one later.
