# RVC WebUI for macOS — plan and current state

Updated: 2026-12-07
Fork: https://github.com/ltillegal/rvc-macos-sequoia
Local checkout: none on this Omarchy box as of 2026-12-05; clone the repository
where you work on it.
Target: macOS 13+ on Apple Silicon, developed against Sequoia

The source of truth is git. Anything that is not in `git log` counts as not
done; this file only summarises the shape of the project and the open tasks.

## What this fork changes

- English-only repository and UI: the locale auto-detection falls back to
  `en_US`, the i18n keys are the English source text, the CJK locale files are
  gone (those languages fall back to English), and every comment and string in
  the tree is English. `LICENSE` keeps the upstream copyright name.
- Python 3.11: `run.sh`, the launcher and CI use Homebrew `python@3.11`
  through `PYTHON_BIN`. Homebrew disabled `python@3.9` on 2026-10-15;
  `python@3.10` is deprecated and goes away on 2027-10-01.
- `fairseq` comes from `One-sixth/fairseq` pinned to a commit: the 0.12.2
  release on PyPI cannot be imported on 3.11 because it uses dataclass
  instances as field defaults.
- PyTorch 2.4.0 / torchvision 0.19.0 / torchaudio 2.4.0 are pinned in
  `requirements.txt`, the launcher and the README. 2.4.x is the last line where
  `torch.load()` defaults to `weights_only=False`, which the RVC checkpoints
  rely on.
- `pip==24.0` is installed before the rest: later versions break the fairseq
  build.
- The bundled app binds Gradio to `127.0.0.1` (`RVC_LISTEN_HOST`). Manual runs
  keep the upstream `0.0.0.0` default.
- One-click `.dmg` installer: `RVC WebUI.app` installs the Homebrew
  dependencies, creates the environment, downloads the models and starts the
  WebUI.
- A ZIP model installer in the UI, atomic writes, and `change_choices()`
  refreshes the model dropdown after an install. Archive paths are validated
  before extraction, with unit tests for traversal, absolute paths and
  duplicate members.
- Poetry metadata is kept only as legacy upstream reference; docs and installs
  use `requirements.txt` / the `.dmg`.
- Text-to-speech tab: `Text to Voice` splits text into sentences, synthesizes
  them with Supertonic 3 (ONNX, ru/en/lt) or macOS `say` (ru/en) and converts
  each chunk with the selected RVC model and the Single Inference settings.
  Supertonic weights (~400 MB) download on first use from a pinned revision.
- Checkpoint variants of one model (`Voice_e25.pth` ... `Voice_e200.pth`) are
  collapsed into a single `Voice.pth`: a plain model wins, otherwise the most
  trained checkpoint; the others move to `assets/weights/.checkpoints/Voice/`.

## Repository layout

| Path | Purpose |
| --- | --- |
| `packaging/launcher.sh` | Frozen into the `.app`; first-run installer and launcher |
| `packaging/build-dmg.sh` | Stages the bundle, writes `Info.plist`, signs (ad-hoc or Developer ID), optionally notarizes, builds the `.dmg` and its `.sha256` |
| `tools/dlmodels.sh` | Downloads the 19 required model files; `--check` reports what is missing |
| `tools/model_installer.py` | ZIP model installer used by the WebUI |
| `tools/check_cjk.py` | Fails when a tracked text file contains CJK; `LICENSE` is exempt |
| `.github/workflows/release.yml` | Build and smoke-test on PRs, dry-run the first launch, publish on tags |
| `.github/workflows/lock.yml` | Regenerates `requirements.lock.txt` on `macos-latest` |
| `.github/workflows/verify.yml` | Installs the lockfile, imports the stack and boots the WebUI on `macos-latest` |
| `.github/workflows/lint.yml` | Runs cheap always-on checks (CJK, Python/shell syntax, YAML/JSON, donation/Poetry guards, installer tests) on every push and pull request |
| `docs/en/` | The only docs that ship inside the bundle; the FAQ tab reads `docs/en/faq_en.md` |

## Installer flow

`RVC WebUI.app` is a shell launcher with a version stamp. On first launch it:

1. Checks for Homebrew and installs `ffmpeg`, `python@3.11` and `aria2` if
   missing (the CI dry-run exercises this for real).
2. Copies `Contents/Resources/app` into
   `~/Library/Application Support/RVC-WebUI/app`, dropping `.venv`, `assets`,
   `.env` and logs from the source tree.
3. Creates `.venv` (recreated when it was built by another Python minor
   version), installs `pip==24.0`, the pinned PyTorch and `requirements.txt`,
   then writes `.setup-<version>`.
4. Runs `tools/dlmodels.sh --check`; downloads only when files are missing.
5. Starts `infer-web.py` on `http://127.0.0.1:7865`.

The setup log lives in `logs/setup.log`; the previous run is kept as
`setup.log.prev` because the failed run is usually the one that matters.

Environment flags used by CI and debugging:

- `RVC_DRY_RUN=1` — install the Homebrew dependencies for real, stop before pip.
- `RVC_SETUP_ONLY=1` — install everything, do not start the WebUI.
- `RVC_NO_TERMINAL=1` — do not re-open the script in Terminal (headless runs).
- `RVC_LISTEN_HOST` — bind address for the WebUI.

## CI and releases

- `release.yml` runs on every pull request: it builds the `.dmg`, opens it,
  checks the bundle layout and the embedded version, verifies the signature and
  runs the launcher with `RVC_DRY_RUN=1` on macOS.
- `lint.yml` runs CJK, Python/shell syntax, YAML/JSON, donation-link, stale-Poetry
  and installer-unit-test checks on every push and pull request, so regressions
  are caught before a macOS runner is used.
- Tags matching `v*` publish `RVC-WebUI-<version>-macos.dmg` plus a `.sha256`
  that verifies from the download directory with
  `shasum -a 256 -c RVC-WebUI-<version>-macos.dmg.sha256`.
- `lock.yml` runs on `workflow_dispatch` and whenever `requirements.txt`
  changes. It installs the real requirements on macOS arm64, checks that the
  torch 2.4 and `gradio_client` 0.2.x pins survive, and uploads
  `requirements.lock.txt` as an artifact (nothing is committed automatically).
  The lock is produced with `pip freeze --all`, because plain `pip freeze`
  drops setuptools and gradio needs `pkg_resources` at import time.
- `verify.yml` runs on `workflow_dispatch`, on changes to either requirements
  file and weekly. It installs `requirements.lock.txt` into a fresh virtualenv
  on macOS arm64, imports every heavyweight dependency, checks that gradio
  still finds `media_data` in `gradio_client`, then boots `infer-web.py` and
  waits for an HTTP answer on `127.0.0.1:7865`. This is the job that proves a
  release installs, so it must be green before tagging.
- Published releases: `v0.3.13` is current. When the speech-specific
  `Roman_speech.pth` is installed it becomes the default voice (the original
  `Roman_rvc.pth` stays available), and the default index is matched to the
  selected voice, so `Roman_rvc.pth` no longer opens with a speech-model
  index. `v0.3.12` loads the preselected voice on
  first use: Gradio only fires a dropdown's `change` event on a user edit, so
  the Roman voice preselected in `v0.3.11` was never passed to `vc.get_vc`
  and the first Convert failed with `'NoneType' object has no attribute
  'pipeline'`. Conversion failures now return `None` instead of a dummy
  `(None, None)` audio tuple, so the UI reports the real error instead of a
  second `tobytes` exception. `v0.3.11` makes the Mac build open
  ready for the bundled Roman voice: `Roman_rvc.pth` is selected, its index
  is chosen from the dropdown, Transpose is 0 and the index rate starts at
  0.55 instead of 0.75 (`tools/defaults.py`); the TTS tab starts on the male
  voice M1. `v0.3.10` fixes distorted WAV downloads:
  the RVC pipeline returns int16 samples scaled to ±32768, and
  `soundfile.write` clipped them to ±1, so the Gradio preview (which normalises
  the array itself) sounded fine while the downloaded file was brick-walled.
  Both the Text to Voice and the Single Inference download paths now convert the
  pipeline output to float32 first (`tools/audio_utils.py`). `v0.3.9` fixes the
  Homebrew PATH for the windowless Finder launch introduced in `v0.3.8`: after
  setup the server runs
  without a Terminal window, the WebUI opens in the browser and a **Quit RVC
  WebUI** button stops it. `v0.3.7` normalises typographic punctuation
  (dashes, curly quotes, ellipsis, NBSP, soft hyphens) before TTS, so pasted
  marketing text no longer fails with "unsupported character", and reports
  engine `ValueError`s as a one-line message. `v0.3.6` fixes the Text to Voice
  engine selector (Gradio 3.34 stringified tuple choices), quiets the root
  logger and makes the launcher open an already running instance instead of
  failing on the port. `v0.3.5` carries the engine fix, `v0.3.4` collapses checkpoint
  variants of one voice into a single `<name>.pth` (a plain model wins,
  otherwise the highest epoch) and moves the rest to
  `assets/weights/.checkpoints/<name>/`, so the voice dropdown lists one entry
  per person. `v0.3.3` adds the Text to Voice tab: Supertonic 3 (ONNX,
  ru/en/lt) or macOS `say` (ru/en) synthesize the text and the selected RVC
  model converts it. `v0.3.2` adds the ZIP model installer
  hardening (traversal, absolute paths and duplicate members are rejected
  before extraction), the raw-string fix for the Windows runtime paths and the
  extra lint checks. `v0.3.1` makes the i18n keys English, removes the CJK
  locale files and fixes extracted models losing their pitch-guidance flag;
  `v0.3.0` introduced Python 3.11 and still works.
  `v0.2.4` is the last build on Python 3.10 and still works, but new installs
  need 3.11 because `python@3.10` is deprecated. `v0.2.3` and older resolve
  `gradio_client` 2.x and fail to start the WebUI on a fresh install; `v0.1.0`
  does not install (disabled `python@3.9`) and `v0.2.0` ships a `.sha256` with
  a `dist/` path. All of them are marked in their release notes and kept for
  history.

## Signing and notarization

`build-dmg.sh` is ad-hoc signing by default. A notarized build needs an Apple
Developer account and these secrets in the repository settings:

| Secret | Value |
| --- | --- |
| `RVC_CODESIGN_IDENTITY` | `Developer ID Application: Name (TEAMID)` |
| `RVC_CODESIGN_P12` | base64 of the exported `.p12` (certificate + private key) |
| `RVC_CODESIGN_P12_PASSWORD` | password of that `.p12` |
| `APPLE_ID` | Apple ID used for notarization |
| `APPLE_TEAM_ID` | team ID |
| `APPLE_APP_PASSWORD` | app-specific password for that Apple ID |
| `RVC_NOTARY_PROFILE` | optional keychain profile from `notarytool store-credentials`; wins over the Apple ID triple |

With the identity set, `release.yml` imports the certificate into a temporary
keychain and `build-dmg.sh` signs the bundle with the hardened runtime,
notarizes a zip of it, staples the ticket into the bundle, then signs,
notarizes and staples the `.dmg`. Without the secrets the workflow logs
`no signing identity configured` and keeps producing the ad-hoc build.

This path has not been run end to end yet: no Apple Developer account is
available. The ad-hoc path is exercised by every pull request.

## Open tasks

- [X] Migrate to Python 3.11: `numba` 0.58.1, `llvmlite` 0.41.1,
      `pyworld` 0.3.5 and a commit-pinned `fairseq` fork. `python@3.10` is
      deprecated and will be disabled on 2027-10-01.
- [X] Harden the ZIP model installer against path traversal and replace stale
      Poetry installation instructions with the actual `requirements.txt` flow.
- [X] Expand the cheap lint checks and verify the release checksum during the
      DMG build.
- [ ] Notarize the app once an Apple Developer account exists. The scaffolding
      is in `build-dmg.sh` and `release.yml` and is gated on the secrets above;
      until then macOS needs right-click -> Open, or
      `xattr -dr com.apple.quarantine "/Applications/RVC WebUI.app"`.
- [X] Remove CJK from the repository: English i18n keys, CJK locale files
      deleted (fallback to English), comments and strings translated, the two
      Chinese Colab notebooks deleted, `tools/check_cjk.py` plus `lint.yml`
      keep it that way. `LICENSE` is the only exemption.
- [X] Regenerate `requirements.lock.txt` on macOS with the torch 2.4 pins.
- [X] Pin `gradio_client` 0.2.x, `huggingface_hub` 0.16.4, `httpx` 0.24.1 and
      setuptools so `import gradio` works on a fresh install, and add the
      `verify` workflow that installs the lockfile and boots the WebUI.
- [X] Strip `plan.md`, `tests/`, `colab/`, `.github/`, `packaging/` and the
      non-English docs from the `.app` bundle.
- [X] Make the FAQ tab fall back to `docs/en/faq_en.md` instead of a traceback.
- [X] Remove the CJK docs (`docs/cn`, `docs/jp`, `docs/kr`, the local setup
      guide) and translate `CONTRIBUTING.md` and the third-party license file.

## Working agreements

1. Git is the source of truth: check `git log` before claiming a task is done.
2. Every change goes through a branch and a pull request; CI must be green.
3. A release is a tag plus a downloaded-and-verified `.sha256`.
4. Do not delete published releases to fix a mistake; mark them in the release
   notes instead.
