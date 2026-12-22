# Data worklog

Append one entry per task, newest last, in the `AGENTS.md` §7 format. Start each with `## <TASK ID>, <date and time IST>`.

## DAT-01, 19 Dec 2026 (IST)

TASK: DAT-01 / smoke set
BRANCH: data/smoke
STATUS: blocked
WHAT CHANGED: scripts/data/README.md documents the blocked smoke build; this worklog records inspection and checks.
HOW TO RUN: Acceptance commands and exact output below.
OUTPUTS: none; no dataset or artifacts produced.
CHOICES: Stopped before implementation under AGENTS.md §1, which requires reporting brief/code conflicts. The supplied image smoke sampler selects three animal classes, while the shared default reserves two species per held-out set. This cannot retain two known image classes. Even reducing holdout_species_per_set to one requires four image classes to retain two known classes. Proposed resolution: select at least four image classes with three real sessions each, use one species per held-out set and a low holdout_min_units in the smoke config. This is a proposal, not an implemented change. No labels, dates or places invented.
RESULTS: none; no smoke data available.
TESTS: Contract suite passed; smoke acceptance probes and artifact validation failed as recorded below. tests/data does not exist.
NOT TESTED: Actual rebuild from scratch, media decoding, session coverage, manifest provenance, downstream pipeline runtime; no builder or dataset is available.
REVIEW FIRST: scripts/sample_lila.py::_smoke_rows and canopy/common/config.py::DEFAULTS.
DOCS UPDATED: scripts/data/README.md.
CONTRACT: needs clarification: smoke class selection versus independent automatic held-out sets; no interface changed.
DEPENDENCIES ADDED: none.
KNOWN ISSUES / RISKS: data/ and configs/smoke.yaml absent in this checkout. Teammate smoke bundles are not present; Aryan/Prachi need to provide them or source metadata and media must be obtained for a revised rebuild. No messages were sent to teammates. Existing sampler lacks per-file URL/licence/author/SHA-1 manifest required by the Data task rules.
TIME SPENT: not measured.

Initial git fetch origin failed (exit 255):
```text
error: cannot open '.git/FETCH_HEAD': Operation not permitted
```
Retried with sandbox escalation: exit 0, no output.
git switch -c data/smoke origin/main: exit 0:
```text
Switched to a new branch 'data/smoke'
branch 'data/smoke' set up to track 'origin/main'.
```
Inspection of scripts/sample_esc50_smoke.py, scripts/sample_lila.py and configs/smoke.yaml ended with exit 1:
```text
cat: configs/smoke.yaml: No such file or directory
```
Data-file discovery also reported:
```text
rg: data: No such file or directory (os error 2)
```

Command: `.venv-core/bin/python scripts/data/make_smoke.py --help`
Exit: 2
```text
.venv-core/bin/python: can't open file '/Users/massgethu/sarvamayam/scripts/data/make_smoke.py': [Errno 2] No such file or directory
```

Command: `.venv-core/bin/python -c 'from canopy.common import load_config; load_config("configs/smoke.yaml")'`
Exit: 1
```text
Traceback (most recent call last):
  File "<string>", line 1, in <module>
  File "/Users/massgethu/sarvamayam/canopy/common/config.py", line 159, in load_config
    raise ConfigError(f"config not found: {path}")
canopy.common.config.ConfigError: config not found: configs/smoke.yaml
```

Command: `.venv-core/bin/python -c 'from pathlib import Path; p=Path("data/smoke"); print("smoke directory exists:", p.is_dir()); assert p.is_dir(), "DATA section 2.4 contents unavailable"'`
Exit: 1
```text
Traceback (most recent call last):
  File "<string>", line 1, in <module>
AssertionError: DATA section 2.4 contents unavailable
smoke directory exists: False
```

Command: `.venv-core/bin/python -m pytest tests/test_contract.py tests/data`
Exit: 4
```text
ERROR: file or directory not found: tests/data

============================= test session starts ==============================
platform darwin -- Python 3.11.18, pytest-9.2.0, pluggy-1.7.0
rootdir: /Users/massgethu/sarvamayam
configfile: pytest.ini
plugins: platformdirs-4.16.0
collected 0 items

============================ no tests ran in 0.00s =============================
```

Command: `.venv-core/bin/python -m pytest tests/test_contract.py`
Exit: 0
```text
============================= test session starts ==============================
platform darwin -- Python 3.11.18, pytest-9.2.0, pluggy-1.7.0
rootdir: /Users/massgethu/sarvamayam
configfile: pytest.ini
plugins: platformdirs-4.16.0
collected 29 items

tests/test_contract.py .............................                     [100%]

============================== 29 passed in 1.16s ==============================
```

Command: `.venv-core/bin/python -m canopy.common smoke`
Exit: 1
```text
no artifacts at artifacts/smoke
```

Documentation commit follow-up: `git diff --check` initially reported
`canopy-docs/worklogs/data.md:103: new blank line at EOF.` Removed the trailing
blank line. `git add canopy-docs/worklogs/data.md scripts/data/README.md` exited 1
because `scripts/data` matches the repository ignore rule. The worklog was staged
and committed; the README is explicitly force-added as source documentation only.
No data files are staged. Initial report push succeeded.


## DAT-01 completion, 19 Dec 2026 23:56 IST

TASK: DAT-01 / real proxy smoke set (supersedes the blocked status above)
BRANCH: data/smoke
STATUS: done
WHAT CHANGED:
- scripts/data/make_smoke.py: deterministic individual-file downloads, bounded retry/cache, attribution parsing, manifest, declared faults and content verification.
- scripts/data/smoke_sources.yaml: source URLs, source columns, class selection, counts and download budget.
- configs/smoke.yaml: shared-loader-compatible ingestion config, no linkage, disjoint single-category dog/cow holdouts, smoke-only holdout_min_units=3.
- tests/data/test_make_smoke.py: source grouping, mixed-label exclusion, animal/noise session isolation, size-cap cleanup, cached reuse and config checks.
- scripts/data/README.md: build/verify/pipeline commands, inputs, outputs, settings, credits and limitations.
HOW TO RUN: Commands and captured output below; run from repository root in .venv-core. First downloads used SSL_CERT_FILE=/etc/ssl/cert.pem and network-enabled execution; completed downloads are reusable offline.
OUTPUTS: Local gitignored data/smoke has 16 audio + 16 images, 32-row metadata.csv and manifest.json; media bytes=14253346. artifacts/smoke contains observations.parquet (32 rows), profile.json, profile.md and stage/pipeline logs. No data or artifact files committed.
CHOICES: User approval and manager D-031 resolved the earlier conflict; rebased on origin/main (1a9c04a, contract 1.4). Explicit dog validation holdout and cow test holdout occur in both modalities, retaining cat/sheep in audio and coyote/deer in images. Rejected global automatic selection because it does not guarantee a holdout in each modality. Every animal class has three real independent source sessions. Three rain clips have three source recordings; three empty frames have three sequences. Source fields remain verbatim/null. Image rights_holder is preserved separately; unavailable per-image author stays null. ESC-50 individual authors/original licences are parsed from upstream LICENSE. Dataset-level licences and source hashes are also recorded. Download only chosen files; no teammate bundles or full media archives required. The unreadable JPEG, audio duplicate and removed empty-frame timestamp are explicitly marked fixtures, not real new observations. Noise selection skips animal sessions without changing the seeded shuffle order.
RESULTS: All DAT-01 acceptance checks pass. Fresh empty-folder rebuild is byte-identical across all 34 output files. Ingest/profile completes in 0.689 s including command overhead; this is not a full model-pipeline timing. Real independent source session counts are three for each category/modality. No accuracy or evaluation metrics produced.
TESTS: Final module/contract suite: 36 passed; load_config, content/provenance/SHA-1/decode checks, empty-folder rebuild, pipeline ingest/profile, profile edge-case assertions and artifact validator all passed. Exact commands/output including failed attempts below.
NOT TESTED: Full model pipeline under five minutes; real split-stage assignment (Brain split module absent), embedding/inference, recognition accuracy and automatic holdout selection. The task's updated acceptance requires ingest/profile, not those missing stages. Fresh-output rebuild reused the downloaded source cache; the initial successful build fetched the real selected media into an initially empty cache. Current upstream master URLs can change on a future cold download; source-content SHA-1s in the local manifest identify this run.
REVIEW FIRST: scripts/data/make_smoke.py::build / verify and scripts/data/smoke_sources.yaml; explicit cross-modality holdout choice.
DOCS UPDATED: scripts/data/README.md, public function/CLI docstrings, this append-only report.
CONTRACT: compliant with 1.4; no interface changes or other-role edits.
DEPENDENCIES ADDED: none (all imports already pinned in requirements-core.txt).
KNOWN ISSUES / RISKS: Category names are source labels, not verified scientific species. Proxies are unrelated and linkage is none. Tiny smoke-only holdout settings are unsuitable for headline evaluation. Missing image authors are not inferred from rights holders. Upstream metadata/media availability and network speed affect cold rebuilds. Earlier blocked entries are retained as history.
TIME SPENT: not measured.

### Download and development failures

Initial sandbox metadata download command (exit 6 after retries):
```sh
curl -fLsS --retry 2 --max-time 60 -A Canopy-Data/1.0 https://raw.githubusercontent.com/karolpiczak/ESC-50/master/meta/esc50.csv -o data/raw/smoke_sources/esc50.csv
curl -fLsS --retry 2 --max-time 60 -A Canopy-Data/1.0 https://storage.googleapis.com/public-datasets-lila/caltechcameratraps/labels/caltech_camera_traps.json.zip -o data/raw/smoke_sources/caltech.zip
```
```text
curl: (6) Could not resolve host: raw.githubusercontent.com
curl: (6) Could not resolve host: raw.githubusercontent.com
curl: (6) Could not resolve host: raw.githubusercontent.com
curl: (6) Could not resolve host: storage.googleapis.com
curl: (6) Could not resolve host: storage.googleapis.com
curl: (6) Could not resolve host: storage.googleapis.com
```
The same individual curl metadata download with network-enabled execution succeeded for ESC-50. The Caltech curl download exhausted retries (exit 28):
```text
curl: (28) Operation timed out after 60006 milliseconds with 150030 out of 9013179 bytes received
curl: (28) Operation timed out after 60004 milliseconds with 169761 out of 9013179 bytes received
curl: (28) Operation timed out after 60003 milliseconds with 1115289 out of 9013179 bytes received
```
Official Azure mirror HEAD probe succeeded (HTTP 200, Content-Length 9013179); an alternative Source Cooperative host probe failed:
```text
curl: (6) Could not resolve host: us-west-2.opendata.source.coop
```
No fallback dataset was substituted. The builder's streaming GCS fetch succeeded and cached the real metadata; individual ESC-50/Caltech media downloaded and decoded successfully. Its first successful real-data build printed the same file counts and byte count as the final run below.

A preparation commit before rebasing encountered the old ignore rule again:
```text
The following paths are ignored by one of your .gitignore files:
scripts/data
hint: Use -f if you really want to add them.
hint: Disable this message with "git config set advice.addIgnoredFile false"
```
Only source files/tests were explicitly staged; the rebase brought in the manager's anchored ignore rules. No media was staged.

### First acceptance pass (includes failed build attempts)

A noise-selection refinement initially filtered the candidate pool before shuffling, which selected different uncached noise files. Both build commands below then hit sandbox DNS restrictions. The final code excludes occupied sessions while retaining the original shuffle order, and the final reruns pass using the completed cache. No labels or media bytes were synthesized to bypass download errors.

```text
$ .venv-core/bin/python -m scripts.data.make_smoke
audio: 1/15 4-161303-A-5.wav
audio: 2/15 2-83934-B-5.wav
audio: 3/15 1-34094-B-5.wav
audio: 4/15 1-57795-A-8.wav
audio: 5/15 4-196671-B-8.wav
audio: 6/15 5-198891-A-8.wav
audio: 7/15 2-114280-A-0.wav
audio: 8/15 3-155312-A-0.wav
audio: 9/15 5-217158-A-0.wav
audio: 10/15 5-253085-B-3.wav
audio: 11/15 2-103427-A-3.wav
audio: 12/15 1-77160-A-3.wav
audio: 13/15 4-160999-A-10.wav
download attempt 1 failed: https://raw.githubusercontent.com/karolpiczak/ESC-50/master/audio/4-160999-A-10.wav: <urlopen error [Errno 8] nodename nor servname provided, or not known>
download attempt 2 failed: https://raw.githubusercontent.com/karolpiczak/ESC-50/master/audio/4-160999-A-10.wav: <urlopen error [Errno 8] nodename nor servname provided, or not known>
download attempt 3 failed: https://raw.githubusercontent.com/karolpiczak/ESC-50/master/audio/4-160999-A-10.wav: <urlopen error [Errno 8] nodename nor servname provided, or not known>
Traceback (most recent call last):
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/urllib/request.py", line 1361, in do_open
    h.request(req.get_method(), req.selector, req.data, headers,
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/http/client.py", line 1351, in request
    self._send_request(method, url, body, headers, encode_chunked)
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/http/client.py", line 1397, in _send_request
    self.endheaders(body, encode_chunked=encode_chunked)
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/http/client.py", line 1346, in endheaders
    self._send_output(message_body, encode_chunked=encode_chunked)
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/http/client.py", line 1106, in _send_output
    self.send(msg)
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/http/client.py", line 1044, in send
    self.connect()
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/http/client.py", line 1516, in connect
    super().connect()
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/http/client.py", line 1010, in connect
    self.sock = self._create_connection(
                ^^^^^^^^^^^^^^^^^^^^^^^^
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/socket.py", line 839, in create_connection
    for res in getaddrinfo(host, port, 0, SOCK_STREAM):
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/socket.py", line 974, in getaddrinfo
    for res in _socket.getaddrinfo(host, port, family, type, proto, flags):
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
socket.gaierror: [Errno 8] nodename nor servname provided, or not known

During handling of the above exception, another exception occurred:

Traceback (most recent call last):
  File "<frozen runpy>", line 198, in _run_module_as_main
  File "<frozen runpy>", line 88, in _run_code
  File "/Users/massgethu/sarvamayam/scripts/data/make_smoke.py", line 283, in <module>
    main()
  File "/Users/massgethu/sarvamayam/scripts/data/make_smoke.py", line 278, in main
    result = build(args.config, args.sources, args.output)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/Users/massgethu/sarvamayam/scripts/data/make_smoke.py", line 143, in build
    cached = downloader.fetch(url)
             ^^^^^^^^^^^^^^^^^^^^^
  File "/Users/massgethu/sarvamayam/scripts/data/make_smoke.py", line 51, in fetch
    with urlopen(Request(url, headers={'User-Agent': self.settings['user_agent']}),
         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/urllib/request.py", line 216, in urlopen
    return opener.open(url, data, timeout)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/urllib/request.py", line 519, in open
    response = self._open(req, data)
               ^^^^^^^^^^^^^^^^^^^^^
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/urllib/request.py", line 536, in _open
    result = self._call_chain(self.handle_open, protocol, protocol +
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/urllib/request.py", line 496, in _call_chain
    result = func(*args)
             ^^^^^^^^^^^
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/urllib/request.py", line 1404, in https_open
    return self.do_open(http.client.HTTPSConnection, req,
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/urllib/request.py", line 1364, in do_open
    raise URLError(err)
urllib.error.URLError: <urlopen error [Errno 8] nodename nor servname provided, or not known>

Exit: 1; elapsed_s: 0.300

$ .venv-core/bin/python -m scripts.data.make_smoke --output /private/tmp/canopy-smoke-rebuild-DAT01
audio: 1/15 4-161303-A-5.wav
audio: 2/15 2-83934-B-5.wav
audio: 3/15 1-34094-B-5.wav
audio: 4/15 1-57795-A-8.wav
audio: 5/15 4-196671-B-8.wav
audio: 6/15 5-198891-A-8.wav
audio: 7/15 2-114280-A-0.wav
audio: 8/15 3-155312-A-0.wav
audio: 9/15 5-217158-A-0.wav
audio: 10/15 5-253085-B-3.wav
audio: 11/15 2-103427-A-3.wav
audio: 12/15 1-77160-A-3.wav
audio: 13/15 4-160999-A-10.wav
download attempt 1 failed: https://raw.githubusercontent.com/karolpiczak/ESC-50/master/audio/4-160999-A-10.wav: <urlopen error [Errno 8] nodename nor servname provided, or not known>
download attempt 2 failed: https://raw.githubusercontent.com/karolpiczak/ESC-50/master/audio/4-160999-A-10.wav: <urlopen error [Errno 8] nodename nor servname provided, or not known>
download attempt 3 failed: https://raw.githubusercontent.com/karolpiczak/ESC-50/master/audio/4-160999-A-10.wav: <urlopen error [Errno 8] nodename nor servname provided, or not known>
Traceback (most recent call last):
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/urllib/request.py", line 1361, in do_open
    h.request(req.get_method(), req.selector, req.data, headers,
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/http/client.py", line 1351, in request
    self._send_request(method, url, body, headers, encode_chunked)
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/http/client.py", line 1397, in _send_request
    self.endheaders(body, encode_chunked=encode_chunked)
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/http/client.py", line 1346, in endheaders
    self._send_output(message_body, encode_chunked=encode_chunked)
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/http/client.py", line 1106, in _send_output
    self.send(msg)
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/http/client.py", line 1044, in send
    self.connect()
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/http/client.py", line 1516, in connect
    super().connect()
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/http/client.py", line 1010, in connect
    self.sock = self._create_connection(
                ^^^^^^^^^^^^^^^^^^^^^^^^
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/socket.py", line 839, in create_connection
    for res in getaddrinfo(host, port, 0, SOCK_STREAM):
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/socket.py", line 974, in getaddrinfo
    for res in _socket.getaddrinfo(host, port, family, type, proto, flags):
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
socket.gaierror: [Errno 8] nodename nor servname provided, or not known

During handling of the above exception, another exception occurred:

Traceback (most recent call last):
  File "<frozen runpy>", line 198, in _run_module_as_main
  File "<frozen runpy>", line 88, in _run_code
  File "/Users/massgethu/sarvamayam/scripts/data/make_smoke.py", line 283, in <module>
    main()
  File "/Users/massgethu/sarvamayam/scripts/data/make_smoke.py", line 278, in main
    result = build(args.config, args.sources, args.output)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/Users/massgethu/sarvamayam/scripts/data/make_smoke.py", line 143, in build
    cached = downloader.fetch(url)
             ^^^^^^^^^^^^^^^^^^^^^
  File "/Users/massgethu/sarvamayam/scripts/data/make_smoke.py", line 51, in fetch
    with urlopen(Request(url, headers={'User-Agent': self.settings['user_agent']}),
         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/urllib/request.py", line 216, in urlopen
    return opener.open(url, data, timeout)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/urllib/request.py", line 519, in open
    response = self._open(req, data)
               ^^^^^^^^^^^^^^^^^^^^^
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/urllib/request.py", line 536, in _open
    result = self._call_chain(self.handle_open, protocol, protocol +
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/urllib/request.py", line 496, in _call_chain
    result = func(*args)
             ^^^^^^^^^^^
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/urllib/request.py", line 1404, in https_open
    return self.do_open(http.client.HTTPSConnection, req,
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/urllib/request.py", line 1364, in do_open
    raise URLError(err)
urllib.error.URLError: <urlopen error [Errno 8] nodename nor servname provided, or not known>

Exit: 1; elapsed_s: 0.227

$ .venv-core/bin/python -m scripts.data.make_smoke --verify-only
{
  "files": {
    "audio": 16,
    "image": 16
  },
  "metadata_rows": 32,
  "bytes": 14253346,
  "classes": {
    "audio": [
      "cat",
      "sheep",
      "dog",
      "cow"
    ],
    "image": [
      "coyote",
      "deer",
      "dog",
      "cow"
    ]
  },
  "coverage": "PASS: real media, provenance, sessions, noise, empty, unreadable, duplicate, missing metadata"
}

Exit: 0; elapsed_s: 0.320

$ .venv-core/bin/python -c 'from canopy.common import load_config; c=load_config("configs/smoke.yaml"); print("load_config: PASS", c.dataset_id, c.root, c["split"])'
load_config: PASS smoke data/smoke {'group_priority': ['session_id', 'site_date', 'source_file', 'obs_id'], 'holdout_val_species': ['dog'], 'holdout_test_species': ['cow'], 'holdout_min_units': 3, 'holdout_species_per_set': 1, 'fractions': {'train': 0.6, 'val': 0.2, 'test': 0.2}}

Exit: 0; elapsed_s: 0.185

$ .venv-core/bin/python -m canopy.pipeline.run --config configs/smoke.yaml --stages ingest,profile

=== ingest: canopy.ingest.stage
[ingest] smoke
  metadata.csv: 32 of 32 rows matched 32 files
  warning: 1 exact duplicate file(s)
  warning: 1 file(s) cannot be decoded
[ingest] in=32 out=32 warnings=2 0.071s

=== profile: canopy.ingest.profile
[profile] smoke
[profile] in=32 out=2 warnings=0 0.019s

ingest    done            0.31s
profile   done            0.21s

All requested stages finished; artifacts match the contract.

Exit: 0; elapsed_s: 0.723

$ .venv-core/bin/python -m canopy.common smoke
artifacts/smoke: contract OK

Exit: 0; elapsed_s: 0.205

$ .venv-core/bin/python -m pytest tests/data tests/test_contract.py
============================= test session starts ==============================
platform darwin -- Python 3.11.18, pytest-9.2.0, pluggy-1.7.0
rootdir: /Users/massgethu/sarvamayam
configfile: pytest.ini
plugins: platformdirs-4.16.0
collected 35 items

tests/data/test_make_smoke.py .....                                      [ 14%]
tests/test_contract.py ..............................                    [100%]

============================== 35 passed in 0.95s ==============================

Exit: 0; elapsed_s: 1.092

```

### Final acceptance pass

```text
$ .venv-core/bin/python -m scripts.data.make_smoke
audio: 1/15 4-161303-A-5.wav
audio: 2/15 2-83934-B-5.wav
audio: 3/15 1-34094-B-5.wav
audio: 4/15 1-57795-A-8.wav
audio: 5/15 4-196671-B-8.wav
audio: 6/15 5-198891-A-8.wav
audio: 7/15 2-114280-A-0.wav
audio: 8/15 3-155312-A-0.wav
audio: 9/15 5-217158-A-0.wav
audio: 10/15 5-253085-B-3.wav
audio: 11/15 2-103427-A-3.wav
audio: 12/15 1-77160-A-3.wav
audio: 13/15 5-193339-A-10.wav
audio: 14/15 4-166661-A-10.wav
audio: 15/15 5-202898-A-10.wav
image: 1/15 5a116c79-23d2-11e8-a6a3-ec086b02610b.jpg
image: 2/15 587eeade-23d2-11e8-a6a3-ec086b02610b.jpg
image: 3/15 58e40c53-23d2-11e8-a6a3-ec086b02610b.jpg
image: 4/15 59af98c0-23d2-11e8-a6a3-ec086b02610b.jpg
image: 5/15 59d41880-23d2-11e8-a6a3-ec086b02610b.jpg
image: 6/15 594b5d69-23d2-11e8-a6a3-ec086b02610b.jpg
image: 7/15 58a1c99c-23d2-11e8-a6a3-ec086b02610b.jpg
image: 8/15 58fd7c67-23d2-11e8-a6a3-ec086b02610b.jpg
image: 9/15 59fe23b8-23d2-11e8-a6a3-ec086b02610b.jpg
image: 10/15 58cfcb49-23d2-11e8-a6a3-ec086b02610b.jpg
image: 11/15 58ff0f74-23d2-11e8-a6a3-ec086b02610b.jpg
image: 12/15 58c0368b-23d2-11e8-a6a3-ec086b02610b.jpg
image: 13/15 58871750-23d2-11e8-a6a3-ec086b02610b.jpg
image: 14/15 59973dda-23d2-11e8-a6a3-ec086b02610b.jpg
image: 15/15 59b2eb79-23d2-11e8-a6a3-ec086b02610b.jpg
{
  "files": {
    "audio": 16,
    "image": 16
  },
  "metadata_rows": 32,
  "bytes": 14253346,
  "classes": {
    "audio": [
      "cat",
      "sheep",
      "dog",
      "cow"
    ],
    "image": [
      "coyote",
      "deer",
      "dog",
      "cow"
    ]
  },
  "coverage": "PASS: real media, provenance, sessions, noise, empty, unreadable, duplicate, missing metadata"
}

Exit: 0; elapsed_s: 1.166

$ .venv-core/bin/python -m scripts.data.make_smoke --output /private/tmp/canopy-smoke-rebuild-DAT01
audio: 1/15 4-161303-A-5.wav
audio: 2/15 2-83934-B-5.wav
audio: 3/15 1-34094-B-5.wav
audio: 4/15 1-57795-A-8.wav
audio: 5/15 4-196671-B-8.wav
audio: 6/15 5-198891-A-8.wav
audio: 7/15 2-114280-A-0.wav
audio: 8/15 3-155312-A-0.wav
audio: 9/15 5-217158-A-0.wav
audio: 10/15 5-253085-B-3.wav
audio: 11/15 2-103427-A-3.wav
audio: 12/15 1-77160-A-3.wav
audio: 13/15 5-193339-A-10.wav
audio: 14/15 4-166661-A-10.wav
audio: 15/15 5-202898-A-10.wav
image: 1/15 5a116c79-23d2-11e8-a6a3-ec086b02610b.jpg
image: 2/15 587eeade-23d2-11e8-a6a3-ec086b02610b.jpg
image: 3/15 58e40c53-23d2-11e8-a6a3-ec086b02610b.jpg
image: 4/15 59af98c0-23d2-11e8-a6a3-ec086b02610b.jpg
image: 5/15 59d41880-23d2-11e8-a6a3-ec086b02610b.jpg
image: 6/15 594b5d69-23d2-11e8-a6a3-ec086b02610b.jpg
image: 7/15 58a1c99c-23d2-11e8-a6a3-ec086b02610b.jpg
image: 8/15 58fd7c67-23d2-11e8-a6a3-ec086b02610b.jpg
image: 9/15 59fe23b8-23d2-11e8-a6a3-ec086b02610b.jpg
image: 10/15 58cfcb49-23d2-11e8-a6a3-ec086b02610b.jpg
image: 11/15 58ff0f74-23d2-11e8-a6a3-ec086b02610b.jpg
image: 12/15 58c0368b-23d2-11e8-a6a3-ec086b02610b.jpg
image: 13/15 58871750-23d2-11e8-a6a3-ec086b02610b.jpg
image: 14/15 59973dda-23d2-11e8-a6a3-ec086b02610b.jpg
image: 15/15 59b2eb79-23d2-11e8-a6a3-ec086b02610b.jpg
{
  "files": {
    "audio": 16,
    "image": 16
  },
  "metadata_rows": 32,
  "bytes": 14253346,
  "classes": {
    "audio": [
      "cat",
      "sheep",
      "dog",
      "cow"
    ],
    "image": [
      "coyote",
      "deer",
      "dog",
      "cow"
    ]
  },
  "coverage": "PASS: real media, provenance, sessions, noise, empty, unreadable, duplicate, missing metadata"
}

Exit: 0; elapsed_s: 1.134

$ .venv-core/bin/python -m scripts.data.make_smoke --verify-only
{
  "files": {
    "audio": 16,
    "image": 16
  },
  "metadata_rows": 32,
  "bytes": 14253346,
  "classes": {
    "audio": [
      "cat",
      "sheep",
      "dog",
      "cow"
    ],
    "image": [
      "coyote",
      "deer",
      "dog",
      "cow"
    ]
  },
  "coverage": "PASS: real media, provenance, sessions, noise, empty, unreadable, duplicate, missing metadata"
}

Exit: 0; elapsed_s: 0.307

$ .venv-core/bin/python -m canopy.pipeline.run --config configs/smoke.yaml --stages ingest,profile --force

=== ingest: canopy.ingest.stage
[ingest] smoke
  metadata.csv: 32 of 32 rows matched 32 files
  warning: 1 exact duplicate file(s)
  warning: 1 file(s) cannot be decoded
[ingest] in=32 out=32 warnings=2 0.059s

=== profile: canopy.ingest.profile
[profile] smoke
[profile] in=32 out=2 warnings=0 0.017s

ingest    done            0.27s
profile   done            0.21s

All requested stages finished; artifacts match the contract.

Exit: 0; elapsed_s: 0.689

$ .venv-core/bin/python -m canopy.common smoke
artifacts/smoke: contract OK

Exit: 0; elapsed_s: 0.207

$ .venv-core/bin/python -m pytest tests/data tests/test_contract.py
============================= test session starts ==============================
platform darwin -- Python 3.11.18, pytest-9.2.0, pluggy-1.7.0
rootdir: /Users/massgethu/sarvamayam
configfile: pytest.ini
plugins: platformdirs-4.16.0
collected 36 items

tests/data/test_make_smoke.py ......                                     [ 16%]
tests/test_contract.py ..............................                    [100%]

============================== 36 passed in 0.98s ==============================

Exit: 0; elapsed_s: 1.125


$ .venv-core/bin/python -m scripts.data.make_smoke --output /private/tmp/canopy-smoke-clean-DAT01
audio: 1/15 4-161303-A-5.wav
audio: 2/15 2-83934-B-5.wav
audio: 3/15 1-34094-B-5.wav
audio: 4/15 1-57795-A-8.wav
audio: 5/15 4-196671-B-8.wav
audio: 6/15 5-198891-A-8.wav
audio: 7/15 2-114280-A-0.wav
audio: 8/15 3-155312-A-0.wav
audio: 9/15 5-217158-A-0.wav
audio: 10/15 5-253085-B-3.wav
audio: 11/15 2-103427-A-3.wav
audio: 12/15 1-77160-A-3.wav
audio: 13/15 5-193339-A-10.wav
audio: 14/15 4-166661-A-10.wav
audio: 15/15 5-202898-A-10.wav
image: 1/15 5a116c79-23d2-11e8-a6a3-ec086b02610b.jpg
image: 2/15 587eeade-23d2-11e8-a6a3-ec086b02610b.jpg
image: 3/15 58e40c53-23d2-11e8-a6a3-ec086b02610b.jpg
image: 4/15 59af98c0-23d2-11e8-a6a3-ec086b02610b.jpg
image: 5/15 59d41880-23d2-11e8-a6a3-ec086b02610b.jpg
image: 6/15 594b5d69-23d2-11e8-a6a3-ec086b02610b.jpg
image: 7/15 58a1c99c-23d2-11e8-a6a3-ec086b02610b.jpg
image: 8/15 58fd7c67-23d2-11e8-a6a3-ec086b02610b.jpg
image: 9/15 59fe23b8-23d2-11e8-a6a3-ec086b02610b.jpg
image: 10/15 58cfcb49-23d2-11e8-a6a3-ec086b02610b.jpg
image: 11/15 58ff0f74-23d2-11e8-a6a3-ec086b02610b.jpg
image: 12/15 58c0368b-23d2-11e8-a6a3-ec086b02610b.jpg
image: 13/15 58871750-23d2-11e8-a6a3-ec086b02610b.jpg
image: 14/15 59973dda-23d2-11e8-a6a3-ec086b02610b.jpg
image: 15/15 59b2eb79-23d2-11e8-a6a3-ec086b02610b.jpg
{
  "files": {
    "audio": 16,
    "image": 16
  },
  "metadata_rows": 32,
  "bytes": 14253346,
  "classes": {
    "audio": [
      "cat",
      "sheep",
      "dog",
      "cow"
    ],
    "image": [
      "coyote",
      "deer",
      "dog",
      "cow"
    ]
  },
  "coverage": "PASS: real media, provenance, sessions, noise, empty, unreadable, duplicate, missing metadata"
}

Exit: 0; elapsed_s: 1.468
Empty-folder rebuild: all 34 files byte-identical (32 media + CSV + manifest).
```

### Generated profile (real output)

```markdown
# Data profile: smoke

32 observations. Written 2026-12-19T18:24:51+00:00.

## Check these first

- 1 exact duplicate file(s)
- 1 file(s) cannot be decoded

## Files

| Kind | Observations | Readable | Duplicates | Hours of audio | Formats |
|---|---|---|---|---|---|
| audio | 16 | 16 | 1 | 0.022 | wav 16 |
| image | 16 | 15 | 0 |  | jpeg 15 |

Files that cannot be decoded (first 20):

| File | Error |
|---|---|
| images/unreadable.jpg | UnidentifiedImageError: cannot identify image file 'images/unreadable.jpg' |

## Missing metadata

| Field | audio | image |
|---|---|---|
| timestamp | 100% | 12% |
| site_id | 100% | 6% |
| session_id | 0% | 6% |
| lat | 100% | 100% |
| elevation_m | 100% | 100% |
| habitat | 100% | 100% |
| env_json | 100% | 100% |
| label | 0% | 6% |

## Labels

8 labels, 0 conflicts, 6 noise observations. Counts leave out duplicates and unreadable files.

| Most common | n |
|---|---|
| cow | 6 |
| dog | 6 |
| cat | 3 |
| sheep | 3 |
| rain | 3 |
| coyote | 3 |
| empty | 3 |
| deer | 3 |

## Time and place

- Dated: 14, of which 14 with a time of day
- First and last (UTC): 2011-06-11T13:48:49+00:00 to 2014-06-06T03:00:12+00:00
- Sites: 11. Sessions: 30
- No coordinates

## Linked audio and images

Method: none (configured: none). 0 groups, 0 observations.
```

### Ingest content assertions

```sh
.venv-core/bin/python - <<'PY'
import json
import pandas as pd
from pathlib import Path
obs=pd.read_parquet("artifacts/smoke/observations.parquet")
real=obs[obs.readable & obs.duplicate_of.isna()]
print("Real readable independent source sessions per category:")
print(real.groupby(["modality","label"]).session_id.nunique().to_string())
p=json.loads(Path("artifacts/smoke/profile.json").read_text())
assert p["n_observations"]==32
assert len(p["unreadable"])==1
assert p["by_modality"]["audio"]["duplicates"]==1
assert p["linkage"]["method_configured"]=="none"
assert obs.link_key.isna().all()
manifest=json.loads(Path("data/smoke/manifest.json").read_text())
missing=manifest["faults"]["missing_timestamp"]["file"]
assert obs.loc[obs.rel_path==missing,"timestamp_raw"].isna().all()
assert real[real.modality=="image"].timestamp.notna().sum()==14
print("Ingest/profile edge-case assertions: PASS; no linked groups; 14 dated images.")
print("Media bytes:",sum(r["bytes"] for r in manifest["files"]))
PY
```

```text
Real readable independent source sessions per category:
modality  label
audio     cat       3
          cow       3
          dog       3
          rain      3
          sheep     3
image     cow       3
          coyote    3
          deer      3
          dog       3
          empty     3
Ingest/profile edge-case assertions: PASS; no linked groups; 14 dated images.
Media bytes: 14253346
Exit: 0
```

Documentation formatting check initially reported:
```text
canopy-docs/worklogs/data.md:748: trailing whitespace.
+modality  label
```
Removed display-only trailing whitespace from captured table headings.
Final `git diff --check` and `git diff --cached --check`: passed, no output.


## DAT-04 ecology, 20 Dec 2026 01:34 IST

TASK: DAT-04 / train-scoped ecological context
BRANCH: data/ecology
STATUS: done
WHAT CHANGED:
- canopy/ecology/stage.py: train/known group fitting, month/grid class-share smoothing, locally supported real-clock hour adjustment, own-ID exclusion, score-only output, empty/idempotent/limit paths and shared stage logs.
- canopy/ecology/counts.py: bounded/retryable GBIF aggregate collector and private own-record membership ledger, using the read-only 60-species remote Git object.
- configs/reference/ecology.yaml: coarse grid, smoothing/support parameters, count paths and API/cache settings; shared dataset config schema unchanged.
- configs/reference/gbif_species_counts.csv and gbif_class_counts.csv: live aggregate source counts, not fabricated samples.
- configs/reference/gbif_ecology_manifest.json: source response/file SHA-1s, request URLs, resolved reference commit and build time. Aggregate author/licence metadata is unavailable and left null rather than invented.
- canopy/ecology/README.md: inputs/outputs, run commands, formula, source exclusion, settings and limits.
- tests/ecology/: explicit synthetic functional fixtures and acceptance/leakage/backend-status regression tests.
HOW TO RUN: From the ecology checkout in its independent .venv-core: `python -m canopy.ecology.counts`; after a GBIF dataset is ingested, `python -m canopy.ecology.counts --own-only --observations artifacts/<ds>/observations.parquet`; `python -m canopy.ecology.stage --config configs/<dataset>.yaml`; `python -m canopy.common <ds>`. Optional --settings points to a Data-owned sidecar. See exact evidence below.
OUTPUTS: 2,880 species count rows and 144 class-denominator rows across 48 month/cell queries, from the 60-species source at ecf4fbff056988ace6baf47a02508830f7964586. The source list was read via git show, never checked out/edited/copied into this branch. CLI acceptance produced artifacts/ecology_acceptance_fixture/eco_scores.parquet with six rows from three explicitly synthetic observations and two training groups, plus logs/ecology.json. All raw API responses, private ledgers, fixture data and generated artifacts remain ignored.
CHOICES: Public counts are a fixed external reference; all candidates, train contributions and hour statistics use train/known only. Ratios use all records of the class in the same month/cell, not only selected species/photos. Add one train contribution per group/species/context after excluding all own GBIF IDs; shrink local shares towards regional class shares. Relative plausibility is normalized to the strongest candidate, and log_prior across known candidates. n_support counts usable distinct training groups of the class, not public records. Hour support must be local to month/cell and verified against timestamp_raw; a date-only midnight is not evidence of a clock. Smoothing choices are configured, not tuned on held-out/test labels. Missing/outside-grid metadata gives no rows. Incomplete/unverified own provenance or inconsistent counts disables the public reference and logs a train-only fallback; do not assume unknown IDs mean zero overlap. Standard-library HTTP plus existing pandas/common helpers avoided new dependencies. No primary decision-category or Brain logic is modified.
RESULTS: Live GBIF probe removed exactly one real counted source record from the species and class denominator. Synthetic unexpected-place plausibility fell from 1.000000 to 0.119565 while the existing KNOWN category stayed unchanged; these are functional checks, not real biodiversity performance. Missing metadata, idempotence and limit-to-full rerun cases pass. Final requested full suite: 135 passed, no skips, in 8.14 s. Full-suite cold/intermediate run before the live-probe fix passed 133 with one skipped in 39.74 s; final run includes the new regression and valid acceptance artifact. Ecology module checks are below one second in the recorded focused runs.
TESTS: All DAT-04 acceptance checks met using explicit fixtures, the live public lookup, the shared validator and the full suite with --ignore tests/vision. Exact commands/output including the failed live probe below. No train/validation/test evaluation metrics produced.
NOT TESTED: Real Nilgiris dataset end-to-end while DAT-02 is paused; downstream Brain fusion integration or ecological predictive accuracy; vision intentionally excluded by user. The live exclusion probe used a real GBIF provenance ID in a one-record functional fixture, not a claimed Canopy training/evaluation run.
REVIEW FIRST: stage.py::reference_counts / fit / score; counts.py::own_ledger and snapshot provenance.
DOCS UPDATED: canopy/ecology/README.md, public docstrings and this worklog.
CONTRACT: compliant with 1.4 / section 7.12; shared load_config/write_table/stage_run used; output has only the six specified columns. No category reads/writes in scoring. No common/schema changes.
DEPENDENCIES ADDED: none. New .venv-core was created from this checkout's requirements-core.txt.
KNOWN ISSUES / RISKS: Coarse opportunistic occurrence counts are not population estimates or calibrated occurrence probabilities. Refresh counts for another region; raw status vocabulary must not substitute for backend query membership. Missing own-ID coverage safely falls back to train-only estimates. No raw data/media/weights committed; only explicitly requested small aggregate configuration tables. DAT-02 remains paused pending Aryan's recordings and the human check; its running jobs and original branch were left alone. On resuming DAT-02, inspect actual file formats and fix audio_glob if recordings are not WAV.
TIME SPENT: not measured.

### Isolation and original pending config

Original folder remained on data/nilgiris. The observed pending configs/nilgiris.yaml change was an older job's rewrite from source-qualified session_id to recording_id and removal of original-ID metadata columns. It was not a finished change, so it was left uncommitted as permitted by the user's conditional instruction. No checkout/branch switch, file edit, job stop or follow-up modification was made there.

The desktop requires managed worktrees, so the actual Git checkout is /Users/massgethu/.codex/worktrees/ecology/sarvamayam, attached to this chat, with the requested /Users/massgethu/sarvamayam-ecology symlink pointing to it. Commands/edits ran only in that checkout. Commands:
```sh
git fetch origin
git worktree add /Users/massgethu/.codex/worktrees/ecology/sarvamayam -b data/ecology origin/main
ln -s /Users/massgethu/.codex/worktrees/ecology/sarvamayam /Users/massgethu/sarvamayam-ecology
git rebase origin/main
uv venv --python 3.11 .venv-core
uv pip install --python .venv-core/bin/python -r requirements-core.txt
```
Observed output (successful setup):
```text
Preparing worktree (new branch 'data/ecology')
branch 'data/ecology' set up to track 'origin/main'.
HEAD is now at c399483 Merge pull request #4 from MassGethu/vision/models-running
Current branch data/ecology is up to date.
Using CPython 3.11.18
Creating virtual environment at: .venv-core
Activate with: source .venv-core/bin/activate
Using Python 3.11.18 environment at: .venv-core
Resolved 43 packages in 9.97s
Installed 43 packages in 325ms
```

### Live count collection (exit 0)

```sh
SSL_CERT_FILE=/etc/ssl/cert.pem .venv-core/bin/python -u -m canopy.ecology.counts
```
```text

GBIF month/cell counts:   0%|          | 0/48 [00:00<?, ?it/s]
GBIF month/cell counts:   2%|▏         | 1/48 [00:01<01:23,  1.78s/it]
GBIF month/cell counts:  10%|█         | 5/48 [00:03<00:23,  1.80it/s]
GBIF month/cell counts:  19%|█▉        | 9/48 [00:05<00:20,  1.90it/s]
GBIF month/cell counts:  21%|██        | 10/48 [00:06<00:23,  1.63it/s]
GBIF month/cell counts:  27%|██▋       | 13/48 [00:07<00:20,  1.68it/s]
GBIF month/cell counts:  35%|███▌      | 17/48 [00:08<00:13,  2.31it/s]
GBIF month/cell counts:  38%|███▊      | 18/48 [00:09<00:12,  2.48it/s]
GBIF month/cell counts:  44%|████▍     | 21/48 [00:09<00:08,  3.14it/s]
GBIF month/cell counts:  46%|████▌     | 22/48 [00:09<00:08,  3.03it/s]
GBIF month/cell counts:  52%|█████▏    | 25/48 [00:10<00:07,  3.27it/s]
GBIF month/cell counts:  54%|█████▍    | 26/48 [00:11<00:07,  2.90it/s]
GBIF month/cell counts:  60%|██████    | 29/48 [00:12<00:06,  2.77it/s]
GBIF month/cell counts:  65%|██████▍   | 31/48 [00:12<00:05,  3.20it/s]
GBIF month/cell counts:  69%|██████▉   | 33/48 [00:13<00:04,  3.19it/s]
GBIF month/cell counts:  75%|███████▌  | 36/48 [00:13<00:02,  4.32it/s]
GBIF month/cell counts:  77%|███████▋  | 37/48 [00:14<00:03,  3.09it/s]
GBIF month/cell counts:  79%|███████▉  | 38/48 [00:14<00:02,  3.40it/s]
GBIF month/cell counts:  85%|████████▌ | 41/48 [00:15<00:01,  3.81it/s]
GBIF month/cell counts:  90%|████████▉ | 43/48 [00:15<00:01,  4.50it/s]
GBIF month/cell counts:  92%|█████████▏| 44/48 [00:15<00:00,  4.93it/s]
GBIF month/cell counts:  94%|█████████▍| 45/48 [00:16<00:00,  3.56it/s]
GBIF month/cell counts:  98%|█████████▊| 47/48 [00:16<00:00,  4.31it/s]
GBIF month/cell counts: 100%|██████████| 48/48 [00:17<00:00,  3.83it/s]
GBIF month/cell counts: 100%|██████████| 48/48 [00:17<00:00,  2.82it/s]
{"species_rows": 2880, "class_rows": 144, "reference_species": 60, "reference_commit": "ecf4fbff056988ace6baf47a02508830f7964586"}
```

Cached rebuild also passed (CSV SHA-1s compared before/after):
```text
$ .venv-core/bin/python -m canopy.ecology.counts (cached rebuild)

GBIF month/cell counts:   0%|          | 0/48 [00:00<?, ?it/s]
GBIF month/cell counts: 100%|██████████| 48/48 [00:00<00:00, 32150.53it/s]
{"species_rows": 2880, "class_rows": 144, "reference_species": 60, "reference_commit": "ecf4fbff056988ace6baf47a02508830f7964586"}

Cached species/class CSVs: byte-identical.
Exit: 0
```

### Failed live own-record probe, then fix

Initial command: `SSL_CERT_FILE=/etc/ssl/cert.pem .venv-core/bin/python data_live_exclusion_check.py` (the temporary probe was subsequently moved to data/ecology/live_exclusion_check.py). The probe's Python process exited 1. A following move command returned 0, so the outer shell status was not the assertion status; no pass is inferred from that.
```text

Own GBIF exclusions:   0%|          | 0/1 [00:00<?, ?it/s]
Own GBIF exclusions: 100%|██████████| 1/1 [00:03<00:00,  3.60s/it]
Own GBIF exclusions: 100%|██████████| 1/1 [00:03<00:00,  3.60s/it]
Removed 1 own GBIF IDs from public counts before fitting
Traceback (most recent call last):
  File "/Users/massgethu/.codex/worktrees/ecology/sarvamayam/data_live_exclusion_check.py", line 24, in <module>
    assert int(base.n_records.sum()-adjusted.n_records.sum())==1
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
AssertionError
```

Diagnosis from the real public response: record 6606060337 had occurrenceStatus DETECTED, despite matching the PRESENT query. The initial helper compared literal raw status strings and wrongly marked it outside the count scope; its printed removal count was also wrong. Fixed both: verify same-filter backend membership by datasetKey/occurrenceID and actual GBIF key, require membership_verified in the ledger, and log actual counted removals. Missing or truncated membership cannot be treated as safe exclusion. A regression reproduces this without network.

Corrected command: `SSL_CERT_FILE=/etc/ssl/cert.pem PYTHONPATH=. .venv-core/bin/python data/ecology/live_exclusion_check.py` (exit 0):
```text

Own GBIF exclusions:   0%|          | 0/1 [00:00<?, ?it/s]
Own GBIF exclusions: 100%|██████████| 1/1 [00:00<00:00,  1.02it/s]
Own GBIF exclusions: 100%|██████████| 1/1 [00:00<00:00,  1.02it/s]
Removed 1 counted own GBIF records; verified 1 provenance IDs before fitting
{"gbif_id": "6606060337", "species_count_removed": 1, "class_count_removed": 1, "input": "explicit single-record provenance fixture; no evaluation labels or metrics"}
```

Focused regression command, `.venv-core/bin/python -m pytest tests/ecology -q` (exit 0):
```text
...........                                                              [100%]
11 passed in 0.50s
```

### CLI artifact acceptance (exit 0 for each command)

```sh
.venv-core/bin/python -m tests.ecology.make_fixture
.venv-core/bin/python -m canopy.ecology.stage --config data/ecology/acceptance/config.yaml --settings data/ecology/acceptance/settings.yaml
.venv-core/bin/python -m canopy.common ecology_acceptance_fixture
```
```text
Synthetic CLI fixture: 3 observations, 2 train groups, 2 species. No real evaluation results.
[ecology] ecology_acceptance_fixture
[ecology] in=3 out=6 warnings=0 0.038s
artifacts/ecology_acceptance_fixture: contract OK
```

The fixture assertions also confirmed: three observations x two candidates = six rows, n_support=2 training groups; the unexpected-place score was 0.119565 versus 1.000000 at the supported place, and the pre-existing decision category remained KNOWN. The stage test compares the entire decisions file bytes before/after, checks valid empty output when metadata is removed, and verifies limited results cannot count as a complete cached run. No real biodiversity accuracy number is claimed.

### Required full test runs

`.venv-core/bin/python -m pytest --ignore tests/vision` before the live-probe correction (exit 0):
```text
============================= test session starts ==============================
platform darwin -- Python 3.11.18, pytest-9.2.0, pluggy-1.7.0
rootdir: /Users/massgethu/.codex/worktrees/ecology/sarvamayam
configfile: pytest.ini
testpaths: tests
plugins: platformdirs-4.16.0
collected 134 items

tests/app/test_app.py .....................                              [ 15%]
tests/audio/test_noise_split.py ..                                       [ 17%]
tests/audio/test_windows.py ......                                       [ 21%]
tests/common/test_config.py ..............                               [ 32%]
tests/data/test_make_smoke.py ......                                     [ 36%]
tests/ecology/test_stage.py ..........                                   [ 44%]
tests/ingest/test_ingest.py .........................                    [ 62%]
tests/pipeline/test_run.py ..........                                    [ 70%]
tests/split/test_brn01b_regressions.py ......                            [ 74%]
tests/split/test_splitter.py .....                                       [ 78%]
tests/test_contract.py s............................                     [100%]

======================= 133 passed, 1 skipped in 39.74s ========================
```

Same full command after the live fix and regression, with the valid synthetic acceptance artifact present (exit 0):
```text
============================= test session starts ==============================
platform darwin -- Python 3.11.18, pytest-9.2.0, pluggy-1.7.0
rootdir: /Users/massgethu/.codex/worktrees/ecology/sarvamayam
configfile: pytest.ini
testpaths: tests
plugins: platformdirs-4.16.0
collected 135 items

tests/app/test_app.py .....................                              [ 15%]
tests/audio/test_noise_split.py ..                                       [ 17%]
tests/audio/test_windows.py ......                                       [ 21%]
tests/common/test_config.py ..............                               [ 31%]
tests/data/test_make_smoke.py ......                                     [ 36%]
tests/ecology/test_stage.py ...........                                  [ 44%]
tests/ingest/test_ingest.py .........................                    [ 62%]
tests/pipeline/test_run.py ..........                                    [ 70%]
tests/split/test_brn01b_regressions.py ......                            [ 74%]
tests/split/test_splitter.py .....                                       [ 78%]
tests/test_contract.py .............................                     [100%]

============================= 135 passed in 8.14s ==============================
```

### Final rebase and parameter rationale

Rebased onto origin/main 8985600 (new vision stage/docs/tests only). Re-ran the selected full suite because module availability can affect orchestration even though vision tests are excluded. Exact `.venv-core/bin/python -m pytest --ignore tests/vision` output (exit 0):
```text
============================= test session starts ==============================
platform darwin -- Python 3.11.18, pytest-9.2.0, pluggy-1.7.0
rootdir: /Users/massgethu/.codex/worktrees/ecology/sarvamayam
configfile: pytest.ini
testpaths: tests
plugins: platformdirs-4.16.0
collected 135 items

tests/app/test_app.py .....................                              [ 15%]
tests/audio/test_noise_split.py ..                                       [ 17%]
tests/audio/test_windows.py ......                                       [ 21%]
tests/common/test_config.py ..............                               [ 31%]
tests/data/test_make_smoke.py ......                                     [ 36%]
tests/ecology/test_stage.py ...........                                  [ 44%]
tests/ingest/test_ingest.py .........................                    [ 62%]
tests/pipeline/test_run.py ..........                                    [ 70%]
tests/split/test_brn01b_regressions.py ......                            [ 74%]
tests/split/test_splitter.py .....                                       [ 78%]
tests/test_contract.py .............................                     [100%]

============================= 135 passed in 8.26s ==============================
```

Default regional_strength=20.0, hour_strength=10.0, and hour_min_groups=20 are configured conservative pseudo-count/support choices, not optimized values. Rejected unsmoothed sparse ratios because they yield unsupported zero/one extremes. Four coarse cells keep the live lookup to 48 month/cell queries and reduce sparsity; finer habitat-scale inference is not claimed.

Final staged/working diff whitespace checks passed with no output. Git author/committer uses configured MassGethu identity; no AI trailers, raw responses, private ledgers, media, environments or artifacts are included. Only requested aggregate count configuration tables are committed.
## DAT-02 first 30-species handoff, 20 Dec 2026 00:31 IST

TASK: DAT-02 / Nilgiris reference, first handoff before expansion
BRANCH: data/nilgiris
STATUS: partial
WHAT CHANGED: configs/reference/nilgiris_species.csv contains 30 sourced species; scripts/data/nilgiris.py and nilgiris_sources.yaml build taxonomy, resume attributed photos and assemble ingestion config; configs/nilgiris.yaml configures the 30-species stage; tests/data/test_nilgiris.py checks provenance rules; scripts/data/README.md and NILGIRIS.md document handoff and limits.
HOW TO RUN: .venv-core/bin/python -m scripts.data.nilgiris --size 30 [--photos | --assemble]; network fetches use SSL_CERT_FILE=/etc/ssl/cert.pem. See commands/output below.
OUTPUTS: 30-row configuration reference, with 19 Aves, 7 Mammalia and 4 Amphibia. The required Nilgiri langur, Nilgiri tahr and lion-tailed macaque are included. Photos are downloading locally under data/raw/nilgiris; coverage and media are not committed.
CHOICES: Source taxonomy and names from GBIF; prefer explicitly preferred English common names, then corroborated names rather than API list order (which included abbreviations and unsuitable synonyms). Verify positive regional occurrence evidence in configured 11–12 N, 76–77 E bounding box; collect photos in DATA's wider region. Regional presence is not a verified distribution boundary. Prioritize the 15 scientific names requested in AUD-02; the exact 13 successful recordings are unavailable. GBIF accepted Acritillas indica replaces the requested synonym Iole indica; the GBIF key is authoritative. All counts have exact query URLs. recording_count is null pending Aryan's inventory; gbif_sound_count is separately measured GBIF Sound occurrence count. No labels, places or dates invented. Human review is pending and user agreed to inspect a sample. No expansion to 60 has occurred at this handoff.
RESULTS: Reference checks passed; all common names and required taxonomy fields are sourced. 30 recording_count values remain null. Three real attributed ESC-50 rain clips are available, separately sourced; expanded noise and wildlife audio await the actual handoff.
TESTS: Module and contract checks passed as captured below. This handoff does not claim completed photo acceptance.
NOT TESTED: Full media quotas, final recent/older coverage, actual wildlife audio joining, manual photo review and final ingestion acceptance. These are outstanding, not fabricated successes.
REVIEW FIRST: Reference URLs/count semantics, scripts/data/nilgiris.py media filtering and observer caps.
DOCS UPDATED: scripts/data/README.md, scripts/data/NILGIRIS.md, public docstrings and this report.
CONTRACT: compliant config via shared load_config; data remains unlinked; cutoff=2025-09-01; four held-out species per set while at 30 species.
DEPENDENCIES ADDED: none.
KNOWN ISSUES / RISKS: No recordings.csv or regional species inventory is tracked on origin/audio/perch-embed or origin/audio/noise-gate; .env is absent here. User directed checking GitHub, then waiting if absent. First photo attempt downloaded six valid images then encountered host/DNS errors. The host HEAD probe subsequently returned HTTP 200 and a resumed download is progressing. GBIF StillImage metadata can include spectrograms; the downloader now explicitly excludes those URLs. No spectrogram was retained in the downloaded six-photo checkpoint. Media licensing is checked independently of occurrence-record licensing.
TIME SPENT: not measured.

First reference command (exit 1):
```sh
SSL_CERT_FILE=/etc/ssl/cert.pem .venv-core/bin/python -u -m scripts.data.nilgiris --size 30
```
```text
Traceback (most recent call last):
  File "<frozen runpy>", line 198, in _run_module_as_main
  File "<frozen runpy>", line 88, in _run_code
  File "/Users/massgethu/sarvamayam/scripts/data/nilgiris.py", line 291, in <module>
    main()
  File "/Users/massgethu/sarvamayam/scripts/data/nilgiris.py", line 287, in main
    reference(source, args.size)
  File "/Users/massgethu/sarvamayam/scripts/data/nilgiris.py", line 154, in reference
    for result in pool.map(describe, keys[start:start+s['workers']]):
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/concurrent/futures/_base.py", line 619, in result_iterator
    yield _result_or_cancel(fs.pop())
          ^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/concurrent/futures/_base.py", line 317, in _result_or_cancel
    return fut.result(timeout)
           ^^^^^^^^^^^^^^^^^^^
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/concurrent/futures/_base.py", line 456, in result
    return self.__get_result()
           ^^^^^^^^^^^^^^^^^^^
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/concurrent/futures/_base.py", line 401, in __get_result
    raise self._exception
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/concurrent/futures/thread.py", line 58, in run
    result = self.fn(*self.args, **self.kwargs)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/Users/massgethu/sarvamayam/scripts/data/nilgiris.py", line 139, in describe
    result, url = source.api('/occurrence/search', {**s['region'], 'taxonKey': key,
                  ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/Users/massgethu/sarvamayam/scripts/data/nilgiris.py", line 92, in api
    return json.loads(self.fetch(url).read_text()), url
                      ^^^^^^^^^^^^^^^
  File "/Users/massgethu/sarvamayam/scripts/data/nilgiris.py", line 62, in fetch
    with urlopen(Request(url, headers={'User-Agent': self.settings['user_agent']}),
         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/urllib/request.py", line 216, in urlopen
    return opener.open(url, data, timeout)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/urllib/request.py", line 525, in open
    response = meth(req, response)
               ^^^^^^^^^^^^^^^^^^^
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/urllib/request.py", line 634, in http_response
    response = self.parent.error(
               ^^^^^^^^^^^^^^^^^^
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/urllib/request.py", line 563, in error
    return self._call_chain(*args)
           ^^^^^^^^^^^^^^^^^^^^^^^
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/urllib/request.py", line 496, in _call_chain
    result = func(*args)
             ^^^^^^^^^^^
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/urllib/request.py", line 643, in http_error_default
    raise HTTPError(req.full_url, code, msg, hdrs, fp)
urllib.error.HTTPError: HTTP Error 400: Bad Request
```

GBIF error diagnosis (public licence filter):
```text
400 Cannot parse http://creativecommons.org/licenses/by/4.0/ into a known License
```
Corrected request filters to GBIF licence enum identifiers; the actual media licence URLs remain in the manifest.

Retry command: same reference command, exit 0. Final cached rerun after common-name selection correction (exit 0):
```text

Resolve seed taxa:   0%|          | 0/18 [00:00<?, ?it/s]
Resolve seed taxa: 100%|██████████| 18/18 [00:00<00:00, 5842.55it/s]
Reference 1: Psilopogon viridis
Reference 2: Acritillas indica
Reference 3: Pycnonotus jocosus
Reference 4: Copsychus saularis
Reference 5: Psilopogon haemacephalus
Reference 6: Centropus sinensis
Reference 7: Dicrurus macrocercus
Reference 8: Leptocoma zeylonica
Reference 9: Halcyon smyrnensis
Reference 10: Orthotomus sutorius
Reference 11: Pycnonotus luteolus
Reference 12: Acridotheres tristis
Reference 13: Prinia socialis
Reference 14: Eudynamys scolopaceus
Reference 15: Oriolus xanthornus
Reference 16: Semnopithecus johnii
Reference 17: Hemitragus hylocrius
Reference 18: Macaca silenus
Reference 19: Pavo cristatus
Reference 20: Elephas maximus
Reference 21: Duttaphrynus melanostictus
Reference 22: Axis axis
Reference 23: Rhacophorus malabaricus
Reference 24: Spilornis cheela
Reference 25: Macaca radiata
Reference 26: Pseudophilautus wynaadensis
Reference 27: Passer domesticus
Reference 28: Bos frontalis
Reference 29: Clinotarsus curtipes
Reference 30: Saxicola caprata
```

`.venv-core/bin/python -m pytest tests/data tests/test_contract.py`:
```text
============================= test session starts ==============================
platform darwin -- Python 3.11.18, pytest-9.2.0, pluggy-1.7.0
rootdir: /Users/massgethu/sarvamayam
configfile: pytest.ini
plugins: platformdirs-4.16.0
collected 42 items

tests/data/test_make_smoke.py ......                                     [ 14%]
tests/data/test_nilgiris.py ......                                       [ 28%]
tests/test_contract.py ..............................                    [100%]

============================== 42 passed in 1.04s ==============================
```


## DAT-02 expansion and running media job, 20 Dec 2026 00:48 IST

TASK: DAT-02 / 60-species expansion after first-30 handoff
BRANCH: data/nilgiris
STATUS: partial
WHAT CHANGED: Expanded reference to 60 species after bca59b0 was pushed; added source synonym preservation for future audio joins, photo review sample/gallery support, strict audit, audio SHA-1 manifest, duplicate filtering and input-boundary tests. Fixed CSV output to LF after git's CRLF whitespace check. Kept all media and raw metadata outside Git.
HOW TO RUN: `.venv-core/bin/python -m scripts.data.nilgiris --size 60 --photos`, then `--assemble`, pipeline ingest/profile, common validator, pytest and `--audit`. Source settings and full commands are in scripts/data/NILGIRIS.md. Active first-30 job uses --size 30; its queued continuation refreshes the 60-row reference before resuming --size 60 --photos, so only one photo-manifest writer runs at a time.
OUTPUTS: 60-row reference with 27 Aves, 18 Mammalia and 15 Amphibia; all common names/taxonomy fields are sourced. First 30 GBIF keys/order retained; candidate_source_url for some rows now points to the expanded facet query. Latest assembly snapshot below: 920 downloaded photos, no supplied wildlife audio, three attributed ESC-50 rain clips. No false zero recording availability is written: reference recording_count remains null until the handoff arrives. Local coverage.csv has species/modality rows with recent, older, undated and handoff availability fields. Review sample has 20 random records from the first 260 downloads; full-size gallery and SHA-1s are local under data/raw/nilgiris/.
CHOICES: Never infer species from images or pretend GBIF Sound counts are Aryan's recordings. User asked checking remote branches; neither origin/audio/perch-embed nor origin/audio/noise-gate tracks recordings.csv or the actual successful-species inventory. Wait for the real handoff as instructed. Missing/unlicensed source recordings are logged and skipped. Code joins GBIF-verified seed synonyms (e.g. Iole indica to Acritillas indica) while retaining the source spelling. Exact duplicate photographs found in different source records will be excluded on the queued resume pass; duplicate provenance is retained and reviewed sample copies preserved. Observer cap is global by supplied observer name. Exact dates are required for observer/day grouping; intervals/partial dates are skipped. Spectrogram URLs are explicitly excluded. Media budget is 5 GiB plus dataset copies, per-file cap 15 MiB. No sources, labels, dates, author names or places invented.
RESULTS: Strict interim audit examined 740 photos: all 740 have explicit open media licences; zero missing authors; max three per observer. It correctly exits 1 for incomplete quotas, exact byte duplicates awaiting cleanup, missing wildlife-audio handoff and pending human review. Current media job continues; no final media count or success is claimed. Unit/contract suite: 45 passed. Interim ingest/profile finished and common validator passed on the generated artifact snapshot; final checks are queued after downloads.
TESTS: Exact acceptance commands and output below, including failures. Synthetic temporary fixtures test the missing audio handoff boundary only; they never enter the real dataset. No recognition or evaluation numbers produced; split unassigned.
NOT TESTED: Completed photo targets/recent quotas, deduplication on the complete real set, actual wildlife audio join, final whole-set licence/coverage audit and completed human review. User asked how to review without expertise; clarified that human acceptance checks obvious data quality, not expert species identification. No human approval is recorded. Reference species labels remain source-provided, not independently expert-verified.
REVIEW FIRST: nilgiris.py::photos / audit / assemble; reference count semantics; source_names aliases.
DOCS UPDATED: scripts/data/README.md, scripts/data/NILGIRIS.md and this append-only worklog.
CONTRACT: config validates against shared loader; linkage none; cutoff 2025-09-01; ten held-out species per set at 60 species. Only Data-owned files edited.
DEPENDENCIES ADDED: none.
KNOWN ISSUES / RISKS: DAT-02 is not done while required media/human/audio acceptance remains incomplete. Queued continuation runs locally under the active execution session; machine/process interruption requires resuming the documented CLI. Logs: /private/tmp/dat02-photos30-retry.log and /private/tmp/dat02-followup.log. Downloads/coverage update locally as the job progresses. Source scarcity or the byte cap can produce explicit deficits; no quota or observer limit is silently relaxed. Folder for Prachi is data/raw/nilgiris; Git contains the reproducible preparation code/reference only, not the photo payload.
TIME SPENT: not measured.

### Expanded reference command (exit 0)

```sh
.venv-core/bin/python -m scripts.data.nilgiris --size 60
```
```text

Resolve seed taxa:   0%|          | 0/18 [00:00<?, ?it/s]
Resolve seed taxa: 100%|██████████| 18/18 [00:00<00:00, 7403.89it/s]
Reference 1: Psilopogon viridis
Reference 2: Acritillas indica
Reference 3: Pycnonotus jocosus
Reference 4: Copsychus saularis
Reference 5: Psilopogon haemacephalus
Reference 6: Centropus sinensis
Reference 7: Dicrurus macrocercus
Reference 8: Leptocoma zeylonica
Reference 9: Halcyon smyrnensis
Reference 10: Orthotomus sutorius
Reference 11: Pycnonotus luteolus
Reference 12: Acridotheres tristis
Reference 13: Prinia socialis
Reference 14: Eudynamys scolopaceus
Reference 15: Oriolus xanthornus
Reference 16: Semnopithecus johnii
Reference 17: Hemitragus hylocrius
Reference 18: Macaca silenus
Reference 19: Pavo cristatus
Reference 20: Elephas maximus
Reference 21: Duttaphrynus melanostictus
Reference 22: Axis axis
Reference 23: Rhacophorus malabaricus
Reference 24: Spilornis cheela
Reference 25: Macaca radiata
Reference 26: Pseudophilautus wynaadensis
Reference 27: Passer domesticus
Reference 28: Bos frontalis
Reference 29: Clinotarsus curtipes
Reference 30: Saxicola caprata
Reference 31: Ratufa indica
Reference 32: Raorchestes signatus
Reference 33: Pycnonotus cafer
Reference 34: Rusa unicolor
Reference 35: Rhacophorus lateralis
Reference 36: Spilopelia chinensis
Reference 37: Semnopithecus priam
Reference 38: Pedostibes tuberculosus
Reference 39: Panthera tigris
Reference 40: Raorchestes akroparallagi
Reference 41: Motacilla maderaspatensis
Reference 42: Sus scrofa
Reference 43: Raorchestes ponmudi
Reference 44: Dinopium benghalense
Reference 45: Cuon alpinus
Reference 46: Raorchestes ochlandrae
Reference 47: Acridotheres fuscus
Reference 48: Panthera pardus
Reference 49: Uperodon triangularis
Reference 50: Ardeola grayii
Reference 51: Semnopithecus hypoleucos
Reference 52: Polypedates occidentalis
Reference 53: Cyornis tickelliae
Reference 54: Herpestes vitticollis
Reference 55: Raorchestes anili
Reference 56: Merops orientalis
Reference 57: Micrixalus saxicola
Reference 58: Muntiacus muntjak
Reference 59: Ghatixalus variabilis
Reference 60: Melursus ursinus
```

First-30 preservation check (CSV rows compared against `git show bca59b0:configs/reference/nilgiris_species.csv`):
```text
First 30 GBIF keys and order preserved in the 60-species reference.
Changed columns within first 30: ['candidate_source_url']
```
The later source_names column records exact candidate names from the sourced GBIF match responses; it is not a new biological assertion.

### First photo download failed (exit 1)

```sh
SSL_CERT_FILE=/etc/ssl/cert.pem .venv-core/bin/python -u -m scripts.data.nilgiris --size 30 --photos
```
Successful download progress bars omitted below; warnings/failures and the traceback are retained. Full local log is /private/tmp/dat02-photos30.log.
```text
Psilopogon viridis:   5%|▌         | 1/20 [00:05<01:35,  5.00s/photo]Request attempt 1 failed: https://inaturalist-open-data.s3.amazonaws.com/photos/608861708/original.jpg: <urlopen error [Errno 54] Connection reset by peer>
Request attempt 1 failed: https://inaturalist-open-data.s3.amazonaws.com/photos/605918033/original.jpg: The read operation timed out
Request attempt 1 failed: https://inaturalist-open-data.s3.amazonaws.com/photos/606318159/original.jpg: The read operation timed out
Request attempt 2 failed: https://inaturalist-open-data.s3.amazonaws.com/photos/605918033/original.jpg: <urlopen error [Errno 65] No route to host>
Request attempt 2 failed: https://inaturalist-open-data.s3.amazonaws.com/photos/606318159/original.jpg: <urlopen error [Errno 65] No route to host>
Request attempt 3 failed: https://inaturalist-open-data.s3.amazonaws.com/photos/605918033/original.jpg: <urlopen error [Errno 8] nodename nor servname provided, or not known>Request attempt 3 failed: https://inaturalist-open-data.s3.amazonaws.com/photos/606318159/original.jpg: <urlopen error [Errno 8] nodename nor servname provided, or not known>
Photo failed 6131185659: <urlopen error [Errno 8] nodename nor servname provided, or not known>
Photo failed 6129823372: <urlopen error [Errno 8] nodename nor servname provided, or not known>
Psilopogon viridis:  10%|█         | 2/20 [01:38<17:10, 57.23s/photo]Request attempt 1 failed: https://inaturalist-open-data.s3.amazonaws.com/photos/611207782/original.jpg: <urlopen error [Errno 8] nodename nor servname provided, or not known>
Request attempt 1 failed: https://inaturalist-open-data.s3.amazonaws.com/photos/610669018/original.jpg: <urlopen error [Errno 8] nodename nor servname provided, or not known>
Request attempt 2 failed: https://inaturalist-open-data.s3.amazonaws.com/photos/611207782/original.jpg: <urlopen error [Errno 8] nodename nor servname provided, or not known>
Request attempt 2 failed: https://inaturalist-open-data.s3.amazonaws.com/photos/610669018/original.jpg: <urlopen error [Errno 8] nodename nor servname provided, or not known>
Request attempt 1 failed: https://inaturalist-open-data.s3.amazonaws.com/photos/610577885/original.jpg: The read operation timed out
Request attempt 3 failed: https://inaturalist-open-data.s3.amazonaws.com/photos/611207782/original.jpg: <urlopen error [Errno 8] nodename nor servname provided, or not known>
Photo failed 6133111819: <urlopen error [Errno 8] nodename nor servname provided, or not known>
Request attempt 3 failed: https://inaturalist-open-data.s3.amazonaws.com/photos/610669018/original.jpg: <urlopen error [Errno 8] nodename nor servname provided, or not known>
Photo failed 6131688786: <urlopen error [Errno 8] nodename nor servname provided, or not known>
Request attempt 1 failed: https://inaturalist-open-data.s3.amazonaws.com/photos/611214445/original.jpg: <urlopen error [Errno 8] nodename nor servname provided, or not known>
Request attempt 1 failed: https://inaturalist-open-data.s3.amazonaws.com/photos/612707433/original.jpg: <urlopen error [Errno 8] nodename nor servname provided, or not known>
Request attempt 2 failed: https://inaturalist-open-data.s3.amazonaws.com/photos/608861708/original.jpg: The read operation timed out
Request attempt 1 failed: https://inaturalist-open-data.s3.amazonaws.com/photos/609430811/original.jpg: The read operation timed out
Request attempt 2 failed: https://inaturalist-open-data.s3.amazonaws.com/photos/610577885/original.jpg: <urlopen error [Errno 8] nodename nor servname provided, or not known>
Request attempt 2 failed: https://inaturalist-open-data.s3.amazonaws.com/photos/611214445/original.jpg: <urlopen error [Errno 8] nodename nor servname provided, or not known>
Request attempt 2 failed: https://inaturalist-open-data.s3.amazonaws.com/photos/612707433/original.jpg: <urlopen error [Errno 8] nodename nor servname provided, or not known>
Request attempt 1 failed: https://inaturalist-open-data.s3.amazonaws.com/photos/609165845/original.jpg: The read operation timed out
Request attempt 2 failed: https://inaturalist-open-data.s3.amazonaws.com/photos/609430811/original.jpg: <urlopen error [Errno 8] nodename nor servname provided, or not known>
Request attempt 2 failed: https://inaturalist-open-data.s3.amazonaws.com/photos/609165845/original.jpg: <urlopen error [Errno 8] nodename nor servname provided, or not known>
Request attempt 3 failed: https://inaturalist-open-data.s3.amazonaws.com/photos/608861708/original.jpg: <urlopen error [Errno 8] nodename nor servname provided, or not known>
Photo failed 6130716102: <urlopen error [Errno 8] nodename nor servname provided, or not known>
Psilopogon viridis:  35%|███▌      | 7/20 [01:43<02:33, 11.82s/photo]Request attempt 1 failed: https://inaturalist-open-data.s3.amazonaws.com/photos/612711467/original.jpg: <urlopen error [Errno 8] nodename nor servname provided, or not known>
Request attempt 3 failed: https://inaturalist-open-data.s3.amazonaws.com/photos/610577885/original.jpg: <urlopen error [Errno 8] nodename nor servname provided, or not known>
Photo failed 6131443582: <urlopen error [Errno 8] nodename nor servname provided, or not known>
Request attempt 1 failed: https://xeno-canto.org/sounds/spectrograms/VZRTPXKNMZ/1071997/colour.png: <urlopen error [Errno 8] nodename nor servname provided, or not known>
Request attempt 3 failed: https://inaturalist-open-data.s3.amazonaws.com/photos/611214445/original.jpg: <urlopen error [Errno 8] nodename nor servname provided, or not known>
Photo failed 6133180231: <urlopen error [Errno 8] nodename nor servname provided, or not known>
Request attempt 3 failed: https://inaturalist-open-data.s3.amazonaws.com/photos/612707433/original.jpg: <urlopen error [Errno 8] nodename nor servname provided, or not known>
Photo failed 6133433784: <urlopen error [Errno 8] nodename nor servname provided, or not known>
Request attempt 1 failed: https://inaturalist-open-data.s3.amazonaws.com/photos/651252640/original.jpg: <urlopen error [Errno 8] nodename nor servname provided, or not known>
Request attempt 1 failed: https://inaturalist-open-data.s3.amazonaws.com/photos/677375742/original.jpg: <urlopen error [Errno 8] nodename nor servname provided, or not known>
Request attempt 2 failed: https://inaturalist-open-data.s3.amazonaws.com/photos/612711467/original.jpg: <urlopen error [Errno 8] nodename nor servname provided, or not known>
Request attempt 3 failed: https://inaturalist-open-data.s3.amazonaws.com/photos/609430811/original.jpg: <urlopen error [Errno 8] nodename nor servname provided, or not known>
Photo failed 6131354186: <urlopen error [Errno 8] nodename nor servname provided, or not known>
Request attempt 2 failed: https://xeno-canto.org/sounds/spectrograms/VZRTPXKNMZ/1071997/colour.png: <urlopen error [Errno 8] nodename nor servname provided, or not known>
Request attempt 2 failed: https://inaturalist-open-data.s3.amazonaws.com/photos/677375742/original.jpg: <urlopen error [Errno 8] nodename nor servname provided, or not known>
Request attempt 3 failed: https://inaturalist-open-data.s3.amazonaws.com/photos/609165845/original.jpg: <urlopen error [Errno 8] nodename nor servname provided, or not known>Request attempt 2 failed: https://inaturalist-open-data.s3.amazonaws.com/photos/651252640/original.jpg: <urlopen error [Errno 8] nodename nor servname provided, or not known>
Photo failed 6130895396: <urlopen error [Errno 8] nodename nor servname provided, or not known>
Psilopogon viridis:  40%|████      | 8/20 [01:45<01:59,  9.98s/photo]Request attempt 3 failed: https://inaturalist-open-data.s3.amazonaws.com/photos/612711467/original.jpg: <urlopen error [Errno 8] nodename nor servname provided, or not known>
Photo failed 6133449924: <urlopen error [Errno 8] nodename nor servname provided, or not known>
Psilopogon viridis:  85%|████████▌ | 17/20 [01:46<00:09,  3.01s/photo]Request attempt 3 failed: https://xeno-canto.org/sounds/spectrograms/VZRTPXKNMZ/1071997/colour.png: <urlopen error [Errno 8] nodename nor servname provided, or not known>
Photo failed 6243892371: <urlopen error [Errno 8] nodename nor servname provided, or not known>
Psilopogon viridis:  90%|█████████ | 18/20 [01:47<00:05,  2.79s/photo]Request attempt 3 failed: https://inaturalist-open-data.s3.amazonaws.com/photos/651252640/original.jpg: <urlopen error [Errno 8] nodename nor servname provided, or not known>Request attempt 3 failed: https://inaturalist-open-data.s3.amazonaws.com/photos/677375742/original.jpg: <urlopen error [Errno 8] nodename nor servname provided, or not known>
Photo failed 6400139615: <urlopen error [Errno 8] nodename nor servname provided, or not known>
Photo failed 6251555509: <urlopen error [Errno 8] nodename nor servname provided, or not known>
Request attempt 1 failed: https://api.gbif.org/v1/occurrence/search?decimalLatitude=8%2C14&decimalLongitude=74.5%2C78&taxonKey=7796884&mediaType=StillImage&license=CC0_1_0&license=CC_BY_4_0&license=CC_BY_NC_4_0&occurrenceStatus=PRESENT&limit=300&offset=300&eventDate=2025-09-01%2C2026-12-20: <urlopen error [Errno 8] nodename nor servname provided, or not known>
Request attempt 2 failed: https://api.gbif.org/v1/occurrence/search?decimalLatitude=8%2C14&decimalLongitude=74.5%2C78&taxonKey=7796884&mediaType=StillImage&license=CC0_1_0&license=CC_BY_4_0&license=CC_BY_NC_4_0&occurrenceStatus=PRESENT&limit=300&offset=300&eventDate=2025-09-01%2C2026-12-20: <urlopen error [Errno 8] nodename nor servname provided, or not known>
Request attempt 3 failed: https://api.gbif.org/v1/occurrence/search?decimalLatitude=8%2C14&decimalLongitude=74.5%2C78&taxonKey=7796884&mediaType=StillImage&license=CC0_1_0&license=CC_BY_4_0&license=CC_BY_NC_4_0&occurrenceStatus=PRESENT&limit=300&offset=300&eventDate=2025-09-01%2C2026-12-20: <urlopen error [Errno 8] nodename nor servname provided, or not known>
Traceback (most recent call last):
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/urllib/request.py", line 1361, in do_open
    h.request(req.get_method(), req.selector, req.data, headers,
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/http/client.py", line 1351, in request
    self._send_request(method, url, body, headers, encode_chunked)
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/http/client.py", line 1397, in _send_request
    self.endheaders(body, encode_chunked=encode_chunked)
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/http/client.py", line 1346, in endheaders
    self._send_output(message_body, encode_chunked=encode_chunked)
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/http/client.py", line 1106, in _send_output
    self.send(msg)
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/http/client.py", line 1044, in send
    self.connect()
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/http/client.py", line 1516, in connect
    super().connect()
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/http/client.py", line 1010, in connect
    self.sock = self._create_connection(
                ^^^^^^^^^^^^^^^^^^^^^^^^
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/socket.py", line 839, in create_connection
    for res in getaddrinfo(host, port, 0, SOCK_STREAM):
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/socket.py", line 974, in getaddrinfo
    for res in _socket.getaddrinfo(host, port, family, type, proto, flags):
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
socket.gaierror: [Errno 8] nodename nor servname provided, or not known

During handling of the above exception, another exception occurred:

Traceback (most recent call last):
  File "<frozen runpy>", line 198, in _run_module_as_main
  File "<frozen runpy>", line 88, in _run_code
  File "/Users/massgethu/sarvamayam/scripts/data/nilgiris.py", line 388, in <module>
    main()
  File "/Users/massgethu/sarvamayam/scripts/data/nilgiris.py", line 381, in main
    photos(source, taxa)
  File "/Users/massgethu/sarvamayam/scripts/data/nilgiris.py", line 225, in photos
    result, url = source.api('/occurrence/search', params)
                  ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/Users/massgethu/sarvamayam/scripts/data/nilgiris.py", line 93, in api
    return json.loads(self.fetch(url).read_text()), url
                      ^^^^^^^^^^^^^^^
  File "/Users/massgethu/sarvamayam/scripts/data/nilgiris.py", line 62, in fetch
    with urlopen(Request(url, headers={'User-Agent': self.settings['user_agent']}),
         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/urllib/request.py", line 216, in urlopen
    return opener.open(url, data, timeout)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/urllib/request.py", line 519, in open
    response = self._open(req, data)
               ^^^^^^^^^^^^^^^^^^^^^
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/urllib/request.py", line 536, in _open
    result = self._call_chain(self.handle_open, protocol, protocol +
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/urllib/request.py", line 496, in _call_chain
    result = func(*args)
             ^^^^^^^^^^^
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/urllib/request.py", line 1404, in https_open
    return self.do_open(http.client.HTTPSConnection, req,
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/Users/massgethu/.local/share/uv/python/cpython-3.11.18-macos-aarch64-none/lib/python3.11/urllib/request.py", line 1364, in do_open
    raise URLError(err)
urllib.error.URLError: <urlopen error [Errno 8] nodename nor servname provided, or not known>
```

Host recovery check:
```sh
curl -fILsS --max-time 20 https://inaturalist-open-data.s3.amazonaws.com/photos/608861708/original.jpg
```
Returned exit 0, HTTP 200, Content-Length 2297886, Content-Type image/jpeg. Retrying the same photo build successfully resumed cached files; that job is still running, so no completion code is invented.

### Interim acceptance checks

`.venv-core/bin/python -m canopy.pipeline.run --config configs/nilgiris.yaml --stages ingest,profile` (exit 0, interim snapshot while photos are being collected):
```text

=== ingest: canopy.ingest.stage
[ingest] nilgiris_v1
  photos.csv: 360 of 360 rows matched 360 files
  audio.csv: 0 of 0 rows matched 0 files
  noise.csv: 3 of 3 rows matched 3 files
  warning: 2 exact duplicate file(s)
[ingest] in=363 out=363 warnings=1 1.072s

=== profile: canopy.ingest.profile
[profile] nilgiris_v1
[profile] in=363 out=2 warnings=0 0.019s

ingest    done            1.35s
profile   done            0.23s

All requested stages finished; artifacts match the contract.
```

`.venv-core/bin/python -m scripts.data.nilgiris --size 60 --assemble` (exit 0):
```text
{"reference_species": 60, "photos": 920, "wildlife_audio": 0, "noise_files": 3, "config": "PASS", "audio_handoff": false}
```

`.venv-core/bin/python -m canopy.common nilgiris_v1` (exit 0):
```text
artifacts/nilgiris_v1: contract OK
```

`.venv-core/bin/python -m pytest tests/data tests/test_contract.py` (exit 0):
```text
============================= test session starts ==============================
platform darwin -- Python 3.11.18, pytest-9.2.0, pluggy-1.7.0
rootdir: /Users/massgethu/sarvamayam
configfile: pytest.ini
plugins: platformdirs-4.16.0
collected 45 items

tests/data/test_make_smoke.py ......                                     [ 13%]
tests/data/test_nilgiris.py ........                                     [ 31%]
tests/test_contract.py ...............................                   [100%]

============================== 45 passed in 1.11s ==============================
```

`.venv-core/bin/python -m scripts.data.nilgiris --size 60 --audit` (exit 1, correctly incomplete):
```text
{
  "reference_species": 60,
  "photos": 740,
  "licensed_files": 740,
  "missing_authors": 0,
  "max_per_observer": 3,
  "media_bytes": 1005790849,
  "photo_deficits": {
    "Prinia socialis": 40,
    "Eudynamys scolopaceus": 60,
    "Oriolus xanthornus": 60,
    "Semnopithecus johnii": 60,
    "Hemitragus hylocrius": 60,
    "Macaca silenus": 60,
    "Pavo cristatus": 60,
    "Elephas maximus": 60,
    "Duttaphrynus melanostictus": 60,
    "Axis axis": 60,
    "Rhacophorus malabaricus": 60,
    "Spilornis cheela": 60,
    "Macaca radiata": 60,
    "Pseudophilautus wynaadensis": 60,
    "Passer domesticus": 60,
    "Bos frontalis": 60,
    "Clinotarsus curtipes": 60,
    "Saxicola caprata": 60,
    "Ratufa indica": 60,
    "Raorchestes signatus": 60,
    "Pycnonotus cafer": 60,
    "Rusa unicolor": 60,
    "Rhacophorus lateralis": 60,
    "Spilopelia chinensis": 60,
    "Semnopithecus priam": 60,
    "Pedostibes tuberculosus": 60,
    "Panthera tigris": 60,
    "Raorchestes akroparallagi": 60,
    "Motacilla maderaspatensis": 60,
    "Sus scrofa": 60,
    "Raorchestes ponmudi": 60,
    "Dinopium benghalense": 60,
    "Cuon alpinus": 60,
    "Raorchestes ochlandrae": 60,
    "Acridotheres fuscus": 60,
    "Panthera pardus": 60,
    "Uperodon triangularis": 60,
    "Ardeola grayii": 60,
    "Semnopithecus hypoleucos": 60,
    "Polypedates occidentalis": 60,
    "Cyornis tickelliae": 60,
    "Herpestes vitticollis": 60,
    "Raorchestes anili": 60,
    "Merops orientalis": 60,
    "Micrixalus saxicola": 60,
    "Muntiacus muntjak": 60,
    "Ghatixalus variabilis": 60,
    "Melursus ursinus": 60
  },
  "recent_below_target": {
    "Eudynamys scolopaceus": 0,
    "Oriolus xanthornus": 0,
    "Semnopithecus johnii": 0,
    "Hemitragus hylocrius": 0,
    "Macaca silenus": 0,
    "Pavo cristatus": 0,
    "Elephas maximus": 0,
    "Duttaphrynus melanostictus": 0,
    "Axis axis": 0,
    "Rhacophorus malabaricus": 0,
    "Spilornis cheela": 0,
    "Macaca radiata": 0,
    "Pseudophilautus wynaadensis": 0,
    "Passer domesticus": 0,
    "Bos frontalis": 0,
    "Clinotarsus curtipes": 0,
    "Saxicola caprata": 0,
    "Ratufa indica": 0,
    "Raorchestes signatus": 0,
    "Pycnonotus cafer": 0,
    "Rusa unicolor": 0,
    "Rhacophorus lateralis": 0,
    "Spilopelia chinensis": 0,
    "Semnopithecus priam": 0,
    "Pedostibes tuberculosus": 0,
    "Panthera tigris": 0,
    "Raorchestes akroparallagi": 0,
    "Motacilla maderaspatensis": 0,
    "Sus scrofa": 0,
    "Raorchestes ponmudi": 0,
    "Dinopium benghalense": 0,
    "Cuon alpinus": 0,
    "Raorchestes ochlandrae": 0,
    "Acridotheres fuscus": 0,
    "Panthera pardus": 0,
    "Uperodon triangularis": 0,
    "Ardeola grayii": 0,
    "Semnopithecus hypoleucos": 0,
    "Polypedates occidentalis": 0,
    "Cyornis tickelliae": 0,
    "Herpestes vitticollis": 0,
    "Raorchestes anili": 0,
    "Merops orientalis": 0,
    "Micrixalus saxicola": 0,
    "Muntiacus muntjak": 0,
    "Ghatixalus variabilis": 0,
    "Melursus ursinus": 0
  },
  "errors": [
    "Exact duplicate photo bytes remain",
    "Aryan wildlife recording handoff missing",
    "Human 20-photo review pending"
  ]
}
```

The generated configuration CSV initially used CRLF line endings; `git diff --cached --check` reported trailing whitespace on configs/reference/nilgiris_species.csv rows 1–31. Corrected write_csv to emit LF; subsequent `git diff --check` passed with no output. This changed formatting only, not species/source values.

### Queued continuation

Observed startup output:
```text
Waiting for first-30 download PID 52021 before continuing to all 60; no concurrent manifest writer.
```
After that process exits, /private/tmp/dat02_followup.py runs, in order:
```sh
.venv-core/bin/python -u -m scripts.data.nilgiris --size 60
.venv-core/bin/python -u -m scripts.data.nilgiris --size 60 --photos
.venv-core/bin/python -u -m scripts.data.nilgiris --size 60 --assemble
.venv-core/bin/python -m canopy.pipeline.run --config configs/nilgiris.yaml --stages ingest,profile --force
.venv-core/bin/python -m canopy.common nilgiris_v1
.venv-core/bin/python -m pytest tests/data tests/test_contract.py
.venv-core/bin/python -m scripts.data.nilgiris --size 60 --audit
```
All commands log their real exit codes in /private/tmp/dat02-followup.log. Those future checks are queued, not reported as passed here.

### Pre-review rebase checkpoint

Rebased onto refreshed origin/main; D-032 concerns app design and does not change DAT-02. The split stage is now present on main, superseding older absence notes; no split or fitting run is part of this Data task.

`.venv-core/bin/python -m pytest tests/data tests/test_contract.py` (exit 0):
```text
============================= test session starts ==============================
platform darwin -- Python 3.11.18, pytest-9.2.0, pluggy-1.7.0
rootdir: /Users/massgethu/sarvamayam
configfile: pytest.ini
plugins: platformdirs-4.16.0
collected 45 items

tests/data/test_make_smoke.py ......                                     [ 13%]
tests/data/test_nilgiris.py ........                                     [ 31%]
tests/test_contract.py ...............................                   [100%]

============================== 45 passed in 1.39s ==============================
```

`.venv-core/bin/python -m canopy.common nilgiris_v1` (exit 0; interim artifact snapshot):
```text
artifacts/nilgiris_v1: contract OK
```

### Environmental-noise completion work and group safety

The earlier note about waiting for expanded ESC-50 noise is superseded: the source is publicly reproducible, so a separate bounded `--noise` job was started for every configured noise label. The metadata selected 1,120 clips across the 28 configured labels; only its actual completed records are counted. A separate 1 GiB noise-cache cap applies, preserving the 5 GiB photo/API budget. Original authors and original clip licence codes are parsed from ESC-50 LICENSE, with dataset licence, source URLs and SHA-1s retained. No recording date/place is invented for ESC-50.

Command (still running; no completion code claimed):
```sh
SSL_CERT_FILE=/etc/ssl/cert.pem .venv-core/bin/python -u -m scripts.data.nilgiris --size 60 --noise
```
The observed checkpoint was 437 completed noise records; the target is produced by metadata filtering, not estimated. Photos at the same checkpoint: 1,220 across 21 species.

Session IDs now namespace the source plus original recording ID to prevent an unrelated ESC-50 source and Xeno-canto recording with the same number sharing a split group. Original IDs remain in metadata. Audio date-only values fall back to the provided source date, not fabricated midnight/time. A temporary synthetic fixture verifies alias joining, unchanged missing coordinates/dates, group identity, attribution and output SHA-1; it does not stand in for the missing real recording handoff.

The strict audit now also verifies supporting audio provenance/checksums and flags an incomplete ESC-50 subset. Basic human review remains pending and is not replaced by expert species claims.

Latest assembly command, `.venv-core/bin/python -m scripts.data.nilgiris --size 60 --assemble` (exit 0; running-download snapshot):
```text
{"reference_species": 60, "photos": 1220, "wildlife_audio": 0, "noise_files": 395, "config": "PASS", "audio_handoff": false}
```

Latest `.venv-core/bin/python -m pytest tests/data tests/test_contract.py` (exit 0):
```text
============================= test session starts ==============================
platform darwin -- Python 3.11.18, pytest-9.2.0, pluggy-1.7.0
rootdir: /Users/massgethu/sarvamayam
configfile: pytest.ini
plugins: platformdirs-4.16.0
collected 45 items

tests/data/test_make_smoke.py ......                                     [ 13%]
tests/data/test_nilgiris.py ........                                     [ 31%]
tests/test_contract.py ...............................                   [100%]

============================== 45 passed in 1.16s ==============================
```


TASK: DAT-02 / released recording handoff resumption (2026-12-20)
BRANCH: data/nilgiris
STATUS: partial
WHAT CHANGED: scripts/data/import_audio_handoff.py verifies the published archive, safely resumes bounded extraction, validates licences/recordists and fully decodes recordings; source settings register actual CSVs. nilgiris.py derives globs from actual suffixes, preserves unavailable dates as null and resolves one noise credit typo via its unique original source recording ID. Reference recording counts now reflect the supplied inventory. Config retains raw audio date/time columns. Tests and module docs updated.
HOW TO RUN: download release below, run importer, assemble, ingest/profile, validator, audit and tests as recorded below.
OUTPUTS: ignored data/raw/nilgiris_audio_handoff/ release and extraction; data/raw/nilgiris/ contains 3,228 photos, 215 wildlife recordings and 1,120 noise clips; coverage.csv records all 60 species by modality. artifacts/nilgiris_v1 contains 4,563 ingested rows and profile outputs. No media or artifacts committed.
CHOICES: Release fingerprint verification precedes extraction; source CSVs remain unchanged. All released clips actually decode as WAV, so WAV globs are correct; builder now follows actual extensions for future handoffs. Raw unavailable date is retained but normalized timestamp stays null. No broadened observer cap or guessed date/place/label. Unique ESC-50 source-ID credit fallback rejects ambiguous matches. Wildlife/noise sources differ and can confound the noise gate.
RESULTS: No fitted model or split metrics. Supplied wildlife inventory: 13 species, 215 recordings (1 recent, 213 older, 1 unknown date). Ingest reports two exact duplicates, not silent deletion. Photo observer maximum is 3; all 3,228 photos have licences and authors. Strict audit remains failed: human review pending, with photo/recent quotas below target as listed below. User explicitly replied “Review not completed yet”; no human approval file created.
TESTS: 49 data/contract tests pass; ingest/profile and artifact validator pass. Strict audit exits 1. Development attempt failed with missing PurePosixPath import, fixed before successful assembly; evidence below.
NOT TESTED: Human photo quality check; independent expert species identification; full model pipeline and evaluation. No claim that all source quotas are obtainable.
REVIEW FIRST: import_audio_handoff.py; noise_attribution; source_timestamp; coverage.csv and review.html (local ignored files).
DOCS UPDATED: scripts/data/README.md, scripts/data/NILGIRIS.md and public helper docstrings.
CONTRACT: compliant; no linkage asserted, source grouping preserved.
DEPENDENCIES ADDED: none
KNOWN ISSUES / RISKS: DAT-02 remains partial until human review; 13 species below photo target and 18 below recent target. Existing ecology worktree left unchanged. Pre-existing untracked .agents/ and .claude/ excluded.
TIME SPENT: not measured

GitHub verification:
`gh release view data-nilgiris-audio-v1 --repo MassGethu/Echo --json tagName,isDraft,assets,url` confirmed published (not draft), uploaded asset nilgiris_audio_v1.zip, 647470481 bytes.
`gh release download data-nilgiris-audio-v1 --repo MassGethu/Echo --pattern nilgiris_audio_v1.zip --dir data/raw/nilgiris_audio_handoff` exited 0.
Release: https://github.com/MassGethu/Echo/releases/tag/data-nilgiris-audio-v1

`.venv-core/bin/python -u -m scripts.data.import_audio_handoff` (exit 0):
```text
{
  "release_url": "https://github.com/MassGethu/Echo/releases/tag/data-nilgiris-audio-v1",
  "archive": "data/raw/nilgiris_audio_handoff/nilgiris_audio_v1.zip",
  "size_bytes": 647470481,
  "sha1": "7680e7502e5a0a4ce666180c3f3c62e617da0723",
  "sha256": "b75aa4dd040c507f63235ea7cfb2b202db5323fe84a2a2e2bcf99a69e9edf392",
  "recordings": 215,
  "species": {
    "Psilopogon viridis": 20,
    "Pycnonotus jocosus": 20,
    "Psilopogon haemacephalus": 4,
    "Centropus sinensis": 8,
    "Dicrurus macrocercus": 11,
    "Leptocoma zeylonica": 20,
    "Halcyon smyrnensis": 20,
    "Orthotomus sutorius": 20,
    "Pycnonotus luteolus": 20,
    "Acridotheres tristis": 12,
    "Prinia socialis": 20,
    "Eudynamys scolopaceus": 20,
    "Oriolus xanthornus": 20
  },
  "extensions": {
    ".wav": 215
  },
  "decoded_formats": {
    "WAV": 215
  },
  "audio_tables": [
    "data/raw/nilgiris_audio_handoff/extracted/xeno_canto/recordings.csv",
    "data/raw/nilgiris_audio_handoff/extracted/xeno_canto_extra/recordings.csv"
  ]
}
```

`.venv-core/bin/python -m scripts.data.nilgiris --size 60 --assemble` (exit 0):
```text
{"reference_species": 60, "photos": 3228, "wildlife_audio": 215, "noise_files": 1120, "config": "PASS", "audio_handoff": true}
```

`.venv-core/bin/python -m canopy.pipeline.run --config configs/nilgiris.yaml --stages ingest,profile --force` (exit 0):
```text
=== ingest: canopy.ingest.stage
[ingest] nilgiris_v1
  photos.csv: 3228 of 3228 rows matched 3228 files
  audio.csv: 215 of 215 rows matched 215 files
  noise.csv: 1120 of 1120 rows matched 1120 files
  decoded 1000/4563
  decoded 2000/4563
  decoded 3000/4563
  decoded 4000/4563
  warning: 2 exact duplicate file(s)
[ingest] in=4563 out=4563 warnings=1 9.608s

=== profile: canopy.ingest.profile
[profile] nilgiris_v1
[profile] in=4563 out=2 warnings=0 0.023s

ingest    done           10.54s
profile   done            0.36s

All requested stages finished; artifacts match the contract.
```

`.venv-core/bin/python -m pytest tests/data tests/test_contract.py` (exit 0):
```text
============================= test session starts ==============================
platform darwin -- Python 3.11.18, pytest-9.2.0, pluggy-1.7.0
rootdir: /Users/massgethu/sarvamayam
configfile: pytest.ini
plugins: platformdirs-4.16.0
collected 49 items

tests/data/test_make_smoke.py ......                                     [ 12%]
tests/data/test_nilgiris.py ............                                 [ 36%]
tests/test_contract.py ...............................                   [100%]

============================== 49 passed in 1.28s ==============================
```

`.venv-core/bin/python -m scripts.data.nilgiris --size 60 --audit` (exit 1):
```text
{
  "reference_species": 60,
  "photos": 3228,
  "licensed_files": 3228,
  "supporting_audio_files": 1335,
  "noise_target": 1120,
  "missing_authors": 0,
  "max_per_observer": 3,
  "media_bytes": 4996409171,
  "photo_deficits": {
    "Raorchestes signatus": 26,
    "Pedostibes tuberculosus": 22,
    "Raorchestes akroparallagi": 5,
    "Raorchestes ponmudi": 34,
    "Raorchestes ochlandrae": 44,
    "Uperodon triangularis": 31,
    "Semnopithecus hypoleucos": 1,
    "Herpestes vitticollis": 12,
    "Raorchestes anili": 42,
    "Micrixalus saxicola": 54,
    "Muntiacus muntjak": 13,
    "Ghatixalus variabilis": 56,
    "Melursus ursinus": 32
  },
  "recent_below_target": {
    "Raorchestes signatus": 8,
    "Rhacophorus lateralis": 18,
    "Semnopithecus priam": 10,
    "Pedostibes tuberculosus": 5,
    "Panthera tigris": 4,
    "Sus scrofa": 18,
    "Raorchestes ponmudi": 8,
    "Cuon alpinus": 7,
    "Raorchestes ochlandrae": 5,
    "Panthera pardus": 8,
    "Uperodon triangularis": 12,
    "Semnopithecus hypoleucos": 6,
    "Herpestes vitticollis": 4,
    "Raorchestes anili": 2,
    "Micrixalus saxicola": 1,
    "Muntiacus muntjak": 4,
    "Ghatixalus variabilis": 2,
    "Melursus ursinus": 5
  },
  "errors": [
    "Human 20-photo review pending"
  ]
}
```

.venv-core/bin/python -m canopy.common nilgiris_v1 (exit 0):
```text
artifacts/nilgiris_v1: contract OK
```

Failed development attempt: `.venv-core/bin/python -m scripts.data.nilgiris --size 60 --noise` repaired the missing noise attribution, then assembly failed (Python exit 1; the enclosing shell’s later ls masked that status). Real output excerpt from /private/tmp/dat02-noise-repair.log:
```text
{"noise_target": 1120, "noise_files": 1120, "noise_labels": 28}
```
The missing PurePosixPath import was added; the successful assembly and tests above follow that fix.

Post-rebase verification: `git fetch origin` and `git rebase origin/main` exited 0 (four commits replayed without conflicts). `.venv-core/bin/python -m pytest tests/data tests/test_contract.py` exited 0 after rebase:
```text
collected 49 items
tests/data/test_make_smoke.py ...... [12%]
tests/data/test_nilgiris.py ............ [36%]
tests/test_contract.py ............................... [100%]
49 passed in 1.17s
```
`git diff --check` exited 0.


TASK: DAT-02 / Xeno-canto recordist-day grouping (2026-12-20)
BRANCH: data/nilgiris
STATUS: partial (grouping complete; split blocked)
WHAT CHANGED: scripts/data/nilgiris.py builds session_id from [Xeno-canto, recordist, source date], falling back to [Xeno-canto, recording_id] for missing/invalid dates; recording_id remains its own column. Source settings and generated config explicitly put session_id before site_date, source_file, obs_id. Focused tests cover same-day/different-person/different-day cases, missing/zero dates and recording-ID preservation.
HOW TO RUN: commands and real output below.
OUTPUTS: rebuilt ignored audio.csv/audio_manifest.json, coverage and observations/profile for nilgiris_v1. No successful new splits artifact; no data files committed.
CHOICES: Use original supplied date, without fabricating unavailable dates. XC778578 has source date 0000-00-00 and session_id ["Xeno-canto", "778578"]. Keep automatic holdout settings unchanged; do not edit Brain-owned splitter. A question about explicit sets was sent, but no approval assumed.
RESULTS: 215 wildlife recordings produce 162 sessions. All 13 audio species have at least three groups; nine satisfy the additional holdout_min_units=20 requirement. Across modalities 56 species meet those basic criteria. Eligibility counts are metadata diagnostics, not final selected holdouts or evaluation metrics. Cross-species group conflicts still constrain selection.
TESTS: 53 data/contract tests pass; artifact validator passes; assembly, ingest and profile pass. Split was run and interrupted after 225.291s in the automatic holdout combination search; it failed with exit -2. The enclosing command returned 0 because its final command was cat; this is not a pipeline pass. An initial sandboxed ps probe failed with operation not permitted; an escalated targeted probe then identified only this split process for interruption.
NOT TESTED: Successful final split allocation; model metrics. Human photo review is still pending.
REVIEW FIRST: audio_session_id and tests/data/test_nilgiris.py. Brain handoff: _auto_holdouts in canopy/split/splitter.py enumerates test combinations without pruning group conflicts and did not finish for this real grouping.
DOCS UPDATED: scripts/data/README.md, scripts/data/NILGIRIS.md, helper docstring and this worklog.
CONTRACT: compliant; existing grouping priority preserved explicitly.
DEPENDENCIES ADDED: none
KNOWN ISSUES / RISKS: Automatic split search blocked; existing DAT-02 human-review and photo-quota limitations remain. Ecology worktree untouched.
TIME SPENT: not measured

`.venv-core/bin/python -m scripts.data.nilgiris --size 60 --assemble`:
```text
{"reference_species": 60, "photos": 3228, "wildlife_audio": 215, "noise_files": 1120, "config": "PASS", "audio_handoff": true}
```

`.venv-core/bin/python -m pytest tests/data tests/test_contract.py`:
```text
============================= test session starts ==============================
platform darwin -- Python 3.11.18, pytest-9.2.0, pluggy-1.7.0
rootdir: /Users/massgethu/sarvamayam
configfile: pytest.ini
plugins: platformdirs-4.16.0
collected 53 items

tests/data/test_make_smoke.py ......                                     [ 11%]
tests/data/test_nilgiris.py ................                             [ 41%]
tests/test_contract.py ...............................                   [100%]

============================== 53 passed in 1.08s ==============================
```

`.venv-core/bin/python -m canopy.pipeline.run --config configs/nilgiris.yaml --stages ingest,profile,split --force`:
```text
=== ingest: canopy.ingest.stage
[ingest] nilgiris_v1
  photos.csv: 3228 of 3228 rows matched 3228 files
  audio.csv: 215 of 215 rows matched 215 files
  noise.csv: 1120 of 1120 rows matched 1120 files
  decoded 1000/4563
  decoded 2000/4563
  decoded 3000/4563
  decoded 4000/4563
  warning: 2 exact duplicate file(s)
[ingest] in=4563 out=4563 warnings=1 9.766s

=== profile: canopy.ingest.profile
[profile] nilgiris_v1
[profile] in=4563 out=2 warnings=0 0.024s

=== split: canopy.split.stage
[split] nilgiris_v1
[split] in=4563 out=0 warnings=1 225.291s
Traceback (most recent call last):
  File "<frozen runpy>", line 198, in _run_module_as_main
  File "<frozen runpy>", line 88, in _run_code
  File "/Users/massgethu/sarvamayam/canopy/split/stage.py", line 44, in <module>
    main()
  File "/Users/massgethu/sarvamayam/canopy/split/stage.py", line 40, in main
    print(run_stage(args.config, force=args.force))
          ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/Users/massgethu/sarvamayam/canopy/split/stage.py", line 25, in run_stage
    result = build_splits(observations, cfg)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/Users/massgethu/sarvamayam/canopy/split/splitter.py", line 201, in build_splits
    val_species, test_species, mode = _holdouts(frame[frame.role == "known"], settings, warnings)
                                      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/Users/massgethu/sarvamayam/canopy/split/splitter.py", line 129, in _holdouts
    return _auto_holdouts(known, settings, warnings)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/Users/massgethu/sarvamayam/canopy/split/splitter.py", line 119, in _auto_holdouts
    test_groups = set().union(*(groups[x] for x in test))
                  ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
KeyboardInterrupt

STOPPED: stage 'split' failed (canopy.split.stage, exit code -2). Full output: artifacts/nilgiris_v1/logs/output/canopy.split.stage.log

ingest    done           10.60s
profile   done            0.31s
split     failed          0.00s
```

`.venv-core/bin/python -m canopy.common nilgiris_v1`:
```text
artifacts/nilgiris_v1: contract OK
```

Metadata check: group ingested rel_path starting audio/ by label, count obs_id and unique session_id; eligible requires units >= shared config holdout_min_units and groups >= 3. Across modalities exclude unreadable/noise/unlabelled source observations. Output:
```json
{
  "wildlife_audio_recordings": 215,
  "wildlife_audio_groups": 162,
  "audio_eligible_species": [
    "Eudynamys scolopaceus",
    "Halcyon smyrnensis",
    "Leptocoma zeylonica",
    "Oriolus xanthornus",
    "Orthotomus sutorius",
    "Prinia socialis",
    "Psilopogon viridis",
    "Pycnonotus jocosus",
    "Pycnonotus luteolus"
  ],
  "all_modality_eligible_species": 56,
  "holdout_min_units": 20,
  "group_priority": [
    "session_id",
    "site_date",
    "source_file",
    "obs_id"
  ],
  "groups_by_audio_species": {
    "Acridotheres tristis": {
      "recordings": 12,
      "groups": 8
    },
    "Centropus sinensis": {
      "recordings": 8,
      "groups": 8
    },
    "Dicrurus macrocercus": {
      "recordings": 11,
      "groups": 10
    },
    "Eudynamys scolopaceus": {
      "recordings": 20,
      "groups": 19
    },
    "Halcyon smyrnensis": {
      "recordings": 20,
      "groups": 14
    },
    "Leptocoma zeylonica": {
      "recordings": 20,
      "groups": 15
    },
    "Oriolus xanthornus": {
      "recordings": 20,
      "groups": 13
    },
    "Orthotomus sutorius": {
      "recordings": 20,
      "groups": 19
    },
    "Prinia socialis": {
      "recordings": 20,
      "groups": 17
    },
    "Psilopogon haemacephalus": {
      "recordings": 4,
      "groups": 4
    },
    "Psilopogon viridis": {
      "recordings": 20,
      "groups": 14
    },
    "Pycnonotus jocosus": {
      "recordings": 20,
      "groups": 19
    },
    "Pycnonotus luteolus": {
      "recordings": 20,
      "groups": 15
    }
  }
}
```

Git follow-up: `git fetch origin` and `git rebase origin/main` passed. Ordinary `git push origin data/nilgiris` was rejected (non-fast-forward) after rebase; use force-with-lease against the previously fetched branch to protect concurrent changes. Post-rebase `.venv-core/bin/python -m pytest tests/data tests/test_contract.py` passed:
```text
============================= test session starts ==============================
platform darwin -- Python 3.11.18, pytest-9.2.0, pluggy-1.7.0
rootdir: /Users/massgethu/sarvamayam
configfile: pytest.ini
plugins: platformdirs-4.16.0
collected 53 items

tests/data/test_make_smoke.py ......                                     [ 11%]
tests/data/test_nilgiris.py ................                             [ 41%]
tests/test_contract.py ...............................                   [100%]

============================== 53 passed in 1.08s ==============================
```


TASK: DAT-02 / user photo approval
BRANCH: data/nilgiris
STATUS: partial
WHAT CHANGED: Recorded explicit user confirmation “I checked the 20 pics. It is fine” in ignored human_review.json with reviewer identified as the user in this chat. Verified all 20 saved sample file SHA-1s before recording checked=true; sample unchanged, originally drawn from 260 photos. Updated module documentation.
HOW TO RUN: .venv-core/bin/python -m scripts.data.nilgiris --size 60 --audit
OUTPUTS: Local human_review.json only; no raw data committed.
CHOICES: Preserve the actual reviewed sample; do not generate a replacement sample or infer expert species verification.
RESULTS: Human-review/provenance errors now empty. Audit still exits 1 for photo deficits in 13 species; recent quotas below target in 18. Existing automatic split-search blocker remains.
TESTS: Audit output below. git diff --check passes; no code changed, no additional unit-test run.
NOT TESTED: Expert species identification; successful automatic split.
REVIEW FIRST: Local human_review.json and saved review_sample.json.
DOCS UPDATED: scripts/data/README.md, scripts/data/NILGIRIS.md.
CONTRACT: compliant
DEPENDENCIES ADDED: none
KNOWN ISSUES / RISKS: DAT-02 remains partial for documented quotas and split blocker; ecology worktree untouched.
TIME SPENT: not measured

Actual approval registration output:
```text
Recorded user approval for 20 unchanged sample files; original population 260.
```
Audit output (exit 1):
```json
{
  "reference_species": 60,
  "photos": 3228,
  "licensed_files": 3228,
  "supporting_audio_files": 1335,
  "noise_target": 1120,
  "missing_authors": 0,
  "max_per_observer": 3,
  "media_bytes": 4996409171,
  "photo_deficits": {
    "Raorchestes signatus": 26,
    "Pedostibes tuberculosus": 22,
    "Raorchestes akroparallagi": 5,
    "Raorchestes ponmudi": 34,
    "Raorchestes ochlandrae": 44,
    "Uperodon triangularis": 31,
    "Semnopithecus hypoleucos": 1,
    "Herpestes vitticollis": 12,
    "Raorchestes anili": 42,
    "Micrixalus saxicola": 54,
    "Muntiacus muntjak": 13,
    "Ghatixalus variabilis": 56,
    "Melursus ursinus": 32
  },
  "recent_below_target": {
    "Raorchestes signatus": 8,
    "Rhacophorus lateralis": 18,
    "Semnopithecus priam": 10,
    "Pedostibes tuberculosus": 5,
    "Panthera tigris": 4,
    "Sus scrofa": 18,
    "Raorchestes ponmudi": 8,
    "Cuon alpinus": 7,
    "Raorchestes ochlandrae": 5,
    "Panthera pardus": 8,
    "Uperodon triangularis": 12,
    "Semnopithecus hypoleucos": 6,
    "Herpestes vitticollis": 4,
    "Raorchestes anili": 2,
    "Micrixalus saxicola": 1,
    "Muntiacus muntjak": 4,
    "Ghatixalus variabilis": 2,
    "Melursus ursinus": 5
  },
  "errors": []
}
```

TASK: DAT-02 / approved explicit holdouts and handoff
BRANCH: data/nilgiris
STATUS: done
WHAT CHANGED: Merged origin/main without rebasing; configs/nilgiris.yaml and scripts/data/nilgiris_sources.yaml carry the manager-approved lists. scripts/data/nilgiris.py preserves them on full rebuild; tests/data/test_nilgiris.py checks generated values. Committed generated split assignment.
HOW TO RUN: .venv-core/bin/python -m canopy.pipeline.run --config configs/nilgiris.yaml --stages ingest,profile,split
OUTPUTS: artifacts/nilgiris_v1/{observations.parquet,profile.json,profile.md,splits.parquet,splits_summary.json}; configs/splits/nilgiris_v1_splits.csv; 4,563 observation/split rows.
CHOICES: Metadata-only manager-approved disjoint sets avoid the unfinished automatic search; initial 30-species handoff retains automatic selection. Accepted 13 photo shortages remain in NILGIRIS.md; licence and observer restrictions unchanged.
RESULTS: ingest 4,563 rows, 2 exact duplicates; split disjoint, no warnings, 124 mixed-group companions excluded. Train known images 1,191 / 40 species; audio 65 / 9 species. No recognition metrics computed.
TESTS: .venv-core/bin/python -m canopy.common nilgiris_v1 => contract OK. .venv-core/bin/python -m pytest -q --ignore tests/vision => 174 passed in 12.16s. git diff --check => passed.
NOT TESTED: Model inference, expert species identification, full real-data rebuild/download.
REVIEW FIRST: explicit holdouts and generated split.
DOCS UPDATED: scripts/data/README.md; shortages retained in scripts/data/NILGIRIS.md.
CONTRACT: compliant
DEPENDENCIES ADDED: none
KNOWN ISSUES / RISKS: Rare-species and recent-photo shortages accepted; proxy source/domain limitations still apply.
TIME SPENT: not measured

TASK: DAT-04 / Nilgiris integration and resumable full-ledger attempt
BRANCH: data/ecology
STATUS: blocked
WHAT CHANGED: Merged origin/main, then data/nilgiris; preserved both worklog histories. Copied Nilgiris observations.parquet and splits.parquet into ignored local artifacts. canopy/ecology/counts.py checkpoints every 25 completed rows and on handled failure; cancels pending futures after exhausted retries/interruption. Existing cache, three retries, 4 MiB response and 64 MiB cache limits retained. Added interruption/cache-resume regression coverage.
HOW TO RUN: .venv-core/bin/python -m canopy.ecology.counts --own-only --observations artifacts/nilgiris_v1/observations.parquet
HOW TO RESUME: .venv-core/bin/python -m canopy.ecology.counts --settings data/ecology/own_single_worker.yaml --own-only --observations artifacts/nilgiris_v1/observations.parquet
HOW TO SCORE: .venv-core/bin/python -m canopy.ecology.stage --config configs/nilgiris.yaml
OUTPUTS: data/ecology/own_records.csv (ignored) has 2,040 rows, all membership_verified=true and included=true, out of 3,228 provenance IDs; 1,188 remain unverified. artifacts/nilgiris_v1/eco_scores.parquet has 132,560 rows from 4,563 input observations; logs/ecology.json has one warning and 0.489 s runtime.
CHOICES: Never trust stale ledger rows instead of cached API responses; missing IDs disable public counts. Four-worker attempt encountered HTTP 429, stopped to avoid queued request flooding. Retried with one worker, then after a pause, retaining the same three-retry/byte caps; both exhausted retries with HTTP 429. Stopped further network attempts after these two mitigation attempts per AGENTS. Partial cache/ledger retained for later resume.
RESULTS: TRAIN-ONLY FALLBACK, not public ecology counts. Applied own-record removals: 0, because all public counts were disabled; 2,040 included records are verified in the partial ledger but are not claimed as subtracted from a live public prior. Exact stage warning: Own GBIF provenance incomplete: public counts disabled; using train groups only.
TESTS: .venv-core/bin/python -m canopy.common nilgiris_v1 => contract OK. .venv-core/bin/python -m pytest -q --ignore tests/vision => 185 passed in 10.00s before cancellation change, then 185 passed, 2 warnings in 11.03s after it (synthetic corrupt audio PySoundFile/audioread warnings). git diff --check passed. First new-test attempt failed on a concurrent completion-order assumption; corrected the assertion and reran. The initial 185-test run before that correction had 1 failed / 184 passed.
NOT TESTED: Complete 3,228-ID public-count decontamination on Nilgiris; public-count real-data path remains blocked. No ecology calibration, model inference, category accuracy or final evaluation metrics claimed.
REVIEW FIRST: counts.own_ledger cancellation/checkpoint behavior, stage provenance fallback, local ledger completeness.
DOCS UPDATED: canopy/ecology/README.md, data worklog.
CONTRACT: compliant train-only output; full DAT-04 acceptance blocked on external GBIF rate limits.
DEPENDENCIES ADDED: none
KNOWN ISSUES / RISKS: GBIF HTTP 429 prevents full ledger; public counts intentionally disabled. This branch includes DAT-02 and its PR must merge after DAT-02 PR #12, never before it. No raw data, artifacts, cache or own-ID ledger committed.


TASK: DAT-02 / PR 12 evidence and visible-animal correction (20 Dec 2026)
BRANCH: data/nilgiris
STATUS: blocked
WHAT CHANGED: Confirmed data/smartwilds e95a259 is committed/pushed before switching; merged origin/main (df1b44b), no rebase/force-push. nilgiris.py reads string/list dynamicProperties.evidenceOfPresence, retains evidence in manifests, quarantines cached existing-download rejections and respects reviewed exclusions on rebuild/refill. nilgiris_review.py renders deterministic contact sheets without inference. Source settings preserve Asian Koel and both approved holdout lists. Added exclusion and per-species curation summary CSVs; regression tests cover evidence, cached existing files, exclusions and rebuilt common name.
HOW TO RUN:
- .venv-core/bin/python -m scripts.data.nilgiris --size 60 --curate-existing
- .venv-core/bin/python -m scripts.data.nilgiris_review
- .venv-core/bin/python -m scripts.data.nilgiris_review --name expanded --ids data/raw/nilgiris/visual_review/expanded_ids.json
- .venv-core/bin/python -m scripts.data.nilgiris --size 60 --photos (two bounded resume passes; logs /tmp/nilgiris-refill.log and /tmp/nilgiris-refill2.log)
- .venv-core/bin/python -m scripts.data.nilgiris_review --name refill1 --ids data/raw/nilgiris/visual_review/refill_ids.json
- .venv-core/bin/python -m scripts.data.nilgiris_review --name refill2 --ids data/raw/nilgiris/visual_review/refill2_ids.json
- .venv-core/bin/python -m scripts.data.nilgiris --size 60 --assemble
- .venv-core/bin/python -m scripts.data.nilgiris --size 60 --review-sample
OUTPUTS: data/raw/nilgiris/{manifest.json,photos.csv,coverage.csv,curation_rejections.json,quarantine/,visual_review/}; final 3,209 photos, 215 wildlife recordings, 1,120 noise clips. Fresh seed-44 review_sheet.jpg and review_sample.json draw 20 from all 3,209; Aadarsh review pending. Original population-260 approval archived under visual_review/prior_approved_sample/. Raw files remain ignored/uncommitted.
CHOICES: Applied evidence rule only from exact cached provenance pages; no loosened licence, observer, retry, query-page or byte caps. Direct contact-sheet/original-image inspection only: no MegaDetector, BioCLIP or project model outputs. Kept distant, dark, blurred and dead animals. A printed Oriolus illustration triggered review of its entire species. Unknown/uncertain distant shapes were conservatively retained rather than removed for quality.
RESULTS: 51 removed by metadata; 24 original photos and 5 refill photos removed by eye (29 total). 61 new downloads inspected, 56 retained. Per-species results: configs/reference/nilgiris_curation_summary.csv (all 60 species). Initial review covered all 1,153 remaining photos across 18 mammals and the three requested birds, plus 380 random samples across the other 39 species; expanded Oriolus review added 50, refills added 61: 1,644 unique images inspected. Exact IDs/SHA-1s in local sheet sidecars, inspected-page ledger in visual_review/checked_pages.json. All final full-review species and retained new IDs were checked against that coverage. Audit: 3,209 licensed, 0 missing authors, max observer count 3, photo bytes 4,940,623,070. Original 13 accepted shortages remain listed in NILGIRIS.md; curation adds tiger/leopard shortfalls, for 15 current shortages.
TESTS:
- .venv-core/bin/python -m pytest -q tests/data/test_nilgiris.py => 28 passed in 0.49s.
- .venv-core/bin/python -m canopy.pipeline.run --config configs/nilgiris.yaml --stages ingest,profile,split --force => ingest/profile done: 4,544 rows, two exact duplicates, no profile warnings. Split was terminated (SIGTERM / exit -15) after detecting automatic-search fallback; no new split result or counts claimed.
- .venv-core/bin/python -m canopy.common nilgiris_v1 => exit 1, splits: obs_id values missing from observations (old 4,563-row split remains stale).
- .venv-core/bin/python -m pytest -q --ignore tests/vision => first attempt during rebuild: 186 passed, 1 failed in 12.74s; repeated after stopping split: 186 passed, 1 failed in 10.67s. Sole failure tests/test_contract.py::test_real_artifacts_match_contract[nilgiris_v1], same stale split error.
- .venv-core/bin/python -m scripts.data.nilgiris --size 60 --audit => exit 1 as expected: human review pending and 15 photo quotas unmet; no other audit errors.
- git diff --check => passed.
NOT TESTED: Completed new disjoint split/contract acceptance; cold full download; expert identification; model inference. No accuracy metrics computed. Aadarsh has not approved the fresh 20-photo sheet.
REVIEW FIRST: New Uperodon triangularis photo 6320062741 shares observer/day ["Kalandika Bhati", "2026-05-12"] with existing validation-holdout Duttaphrynus melanostictus 6320450729 and known companion Pseudophilautus wynaadensis 6320726302. Read-only metadata inspection confirmed the intersection, and splitter source inspection confirmed this triggers automatic selection. Stopped as instructed; neither holdout lists nor split code changed. Manager decision needed: may the conflicting new refill be skipped for split compatibility and replaced under the same rules? This is not a no-visible-animal exclusion.
DOCS UPDATED: scripts/data/{README.md,NILGIRIS.md}; provenance/curation docstrings.
CONTRACT: blocked; stale previous split disagrees with rebuilt observations.
DEPENDENCIES ADDED: none
KNOWN ISSUES / RISKS: PR 12 remains unmerged and acceptance is blocked on holdout-group conflict plus the requested human sample check. The old tracked split CSV is unchanged and explicitly stale, not a regenerated result. PR: https://github.com/MassGethu/Echo/pull/12
TIME SPENT: not measured


TASK: DAT-02 / PR 12 ready after approved split-conflict removal (20 Dec 2026)
BRANCH: data/nilgiris
STATUS: done
WHAT CHANGED: Fetched origin and merged origin/main at 8511e5b. Added configs/reference/nilgiris_split_conflicts.csv for manager-approved 6320062741 removal, separate from no-visible-animal exclusions. nilgiris.py persists metadata split rejections and rejects a refill whose observer/day already contains an opposite fixed-holdout species, including pending candidates. Cached curation/rebuild honors the separate list. Tests cover both directions, clocks within the same day, different observer/day, same-set/known species, separate rejection persistence and cached quarantine. Rebuilt and committed configs/splits/nilgiris_v1_splits.csv; holdout lists and canopy/split unchanged.
HOW TO RUN: .venv-core/bin/python -m scripts.data.nilgiris --size 60 --curate-existing; .venv-core/bin/python -m scripts.data.nilgiris --size 60 --photos; .venv-core/bin/python -m scripts.data.nilgiris --size 60 --assemble; .venv-core/bin/python -m canopy.pipeline.run --config configs/nilgiris.yaml --stages ingest,profile,split --force
OUTPUTS: 3,208 photos + 215 wildlife recordings + 1,120 noise clips = 4,543 observations/split rows. No replacement was available within unchanged limits, and no new files were downloaded/retained in this pass. Cumulative removals 51 evidence, 29 visual (5 from refills), 1 split conflict; 61 new downloads inspected, 55 retained. Per-species summary CSV updated with separate split-conflict column. Local receipt human_review.json remains ignored.
CHOICES: Manager explicitly approved dropping 6320062741 for metadata compatibility and accepting a shortage. No licence/observer/evidence/query/byte rule relaxed. Current seed-44 sheet and sample JSON were not redrawn or modified.
HUMAN APPROVAL: Aadarsh explicitly confirmed on 2026-12-20 that every photo in the current sheet shows an animal. Scope: visible animal only, NOT species identification. Original population 3,209; seed 44. Sheet SHA-1 492061c31ce1018a210ba78b14f50534577a1722; sample JSON SHA-1 c4bba8b7dc1cef151167c7cc9911c1af90ad2760. Approved record IDs: 6234707131, 6399526450, 6422419618, 6870614341, 4994241663, 5215729184, 6188222165, 5897438725, 6147461631, 3415974287, 5897404062, 6452273119, 2596241775, 4903749382, 5153832288, 6952743429, 6398867426, 6869199093, 6159572830, 6869686362. Removed photo 6320062741 is not in this sample. Local receipt binds each approved ID/filename/SHA-1 with checked=true and reviewer/date/scope.
RESULTS: Disjoint fixed holdouts, zero split warnings, 127 mixed-group companions excluded. Split counts (photos / wildlife audio / noise audio): train 1181/66/669; val 396/26/217; test 381/30/234; holdout_val 600/40/0; holdout_test 536/40/0; excluded 114/13/0. Train known coverage: 40 image species, 9 audio species. No recognition metrics computed.
TESTS: .venv-core/bin/python -m pytest -q tests/data/test_nilgiris.py => 34 passed in 0.53s. Pipeline command above => all three stages completed; ingest 4,543 rows with two exact duplicate files, profile no warnings, split no warnings. .venv-core/bin/python -m canopy.common nilgiris_v1 => contract OK. .venv-core/bin/python -m pytest -q --ignore tests/vision => 216 passed, 2 synthetic corrupt-audio warnings in 12.40s. .venv-core/bin/python -m scripts.data.nilgiris --size 60 --audit => errors=[]; exit 1 solely for 15 accepted photo quota shortages, not pending human review. All 3,208 files licensed, no missing authors, observer maximum 3. git diff --check passed.
NOT TESTED: Cold full download, expert species identification, model inference. Existing audio-v1 inventory unchanged; audio-v2 not imported or assumed published.
REVIEW FIRST: split-conflict guard, separate list, new split CSV, approval receipt provenance recorded above.
DOCS UPDATED: scripts/data/README.md and NILGIRIS.md; original accepted shortages retained.
CONTRACT: compliant
DEPENDENCIES ADDED: none
KNOWN ISSUES / RISKS: Accepted shortages and opportunistic-source/domain limitations remain. PR 12 is ready to merge; manager merges, not Data. PR 14 depends on it and must merge second. No SmartWilds or Kenya media downloaded.
TIME SPENT: not measured


TASK: GHO-01 / clean the Ghost Population (21 Dec 2026)
BRANCH: data/ghost-clean
STATUS: done
WHAT CHANGED: canopy/ghost/clean/__init__.py reads only the six contracted files, normalizes and validates cells, quarantines ambiguous keys, preserves missing outputs, and writes contract tables/report/stage log. findings.py generates FINDINGS.md from clean artifacts. README.md documents rules, all flag templates and limits. tests/ghost/test_clean_stage.py covers known dirt, exact flags, nulls, idempotence, malformed rows, conflicting duplicates and CAL boundaries.
HOW TO RUN: source .venv-core/bin/activate; python -m canopy.ghost.run --config configs/ghost/ghost_v1.yaml --stages clean; python -m tests.fixtures.ghost.make_raw; python -m canopy.ghost.run --config configs/ghost/ghost_fixture.yaml --stages clean; python -m canopy.ghost.clean.findings; python -m canopy.common ghost_v1
OUTPUTS: artifacts/ghost_v1/ contains six parquet tables, cleaning_report.json and logs/clean.json. Real row counts: {"ghost_sites": 120, "ghost_species": 10, "ghost_surveys": 5760, "ghost_detections": 57600, "ghost_habitat": 480, "ghost_truth": 2400}. Fixture row counts: sites 24, species 6, surveys 1152, detections 6912, habitat 96, truth 288. All raw data and artifacts remain ignored.
CHOICES: Use existing pandas and shared schema/writers; no new dependencies. Preserve zeros and missing detector output separately. Exact duplicates are removed before cell fixes so cell counts exclude duplicate copies; counts overlap across issues. Normalized identical duplicates retain one survivor with a flag; disagreeing keys quarantine all rows, including disagreements between distinct invalid values. Required invalid cells are dropped because their schema forbids null; nullable invalid cells stay null. Membership in CAL is derived from normalized reference site IDs even if their occupied values are malformed. No inferred correction from encoded survey IDs: contradictions remain flagged. The report timestamp is the newest input mtime to make repeated outputs byte-identical; stage timing logs vary as required by stage_run.
RESULTS: Real synthetic organiser data: 120 sites, 60 CAL / 60 BLIND, 20 of each per region. 4,702 blank detections remain null, not zero. Exact duplicates removed: surveys 104, detectors 1,037, habitat 12. After normalization: orphan detectors 0, surveys without detector rows 0, conflicting keys 0. Literal unnormalized comparisons gave 1,652 orphan rows and 101 surveys without detector IDs; these are not actual missing references. Survey flags affect 1,136 rows, detector flags 8,522, habitat flags 89. CAL early-to-late occupancy deltas: CENTRAL -0.0850, NORTH -0.0350, SOUTH -0.0225; raw all-site detector deltas -0.0298, -0.0547, +0.0479 respectively. Active-minute late/early ratios CENTRAL 0.4734, NORTH 0.5449, SOUTH 1.0440. CAL detection when present F1 0.2425, F2 0.2941; pooled false-detection ratio F2/F1 2.283. These are descriptive rates, not held-out model metrics or causal firmware estimates. FINDINGS includes region/wave denominators, zero-minute shares, firmware/time-of-day shares, missingness, occupancy and firmware/modality detection/false-detection rates.
CLEANING_REPORT COUNTS (real, nonzero; counts are per issue, not additive):
sites.csv: none
species.csv: none
surveys.csv: active_above_scheduled=15 (null); exact_duplicate=104 (drop); invalid_active_minutes=19 (null); invalid_noise_index=37 (null); invalid_obstruction_index=39 (null); invalid_rain_index=34 (null); missing_active_minutes=57 (null); missing_effort_fraction=91 (null); missing_noise_index=129 (null); missing_obstruction_index=153 (null); missing_rain_index=139 (null); normalized_firmware=110 (normalize); normalized_modality=88 (normalize); normalized_site_id=99 (normalize); normalized_survey_id=98 (normalize); normalized_time_of_day=53 (normalize); normalized_wave=87 (normalize)
detector_outputs.csv: boolean_reported_detection=211 (normalize); exact_duplicate=1037 (drop); invalid_event_count=135 (null); invalid_model_score=195 (null); missing_event_count=4695 (null); missing_model_score=5078 (null); missing_reported_detection=4702 (null); normalized_species_id=715 (normalize); normalized_survey_id=658 (normalize); percentage_model_score=260 (divide_100)
habitat_by_wave.csv: exact_duplicate=12 (drop); invalid_canopy_fraction=4 (null); invalid_disturbance_index=5 (null); invalid_water_availability=6 (null); missing_canopy_fraction=6 (null); missing_disturbance_index=10 (null); missing_fragmentation=14 (null); missing_water_availability=14 (null); normalized_site_id=16 (normalize); normalized_wave=9 (normalize)
reference_occupancy.csv: none
Zero counts for all files: invalid_required_row, unknown_reference, conflicting_duplicate; orphan_survey=0 and no_detector_rows=0 also explicitly recorded. Inputs include raw row counts and SHA-1 in the local report.
TESTS: python -m canopy.ghost.run --config configs/ghost/ghost_v1.yaml --stages clean => in=67523 out=66370 warnings=0, contract OK. Fixture equivalent after python -m tests.fixtures.ghost.make_raw => in=8537 out=8478 warnings=0, contract OK. python -m canopy.common ghost_v1 => contract OK. pytest -q tests/test_contract.py => 43 passed. pytest -q --ignore=tests/vision --ignore=tests/audio => 250 passed, one unrelated joblib physical-core warning, 23.86s. The six clean tests use make_raw in tmp directories: exact known counts (6/30/3 duplicates, 20 orphans), flagged rows (134/769/8), 338 retained null detections, BLIND truth exclusion, all non-log output bytes identical on rerun, bad nullable/required values, conflict/mismatch/no-output handling, invalid-truth CAL membership and percentage/outlier parsing. A test assertion originally selected MultiIndex columns incorrectly; corrected to select row tuples. Initial development failures: shared key/null attribute names, pandas string dtype assignment, and findings merging region twice; corrected before passing checks.
NOT TESTED: Downstream occupancy/plan/evaluate implementations and expert ecological interpretation. Missing files/columns remain structural failures; arbitrary malformed CSV syntax is not a row-level recovery promise. No media inference or outside downloads performed.
REVIEW FIRST: conflicting-key quarantine, reference-file CAL membership, missing-output denominators, source-time report determinism, required-null workaround.
DOCS UPDATED: module README, generated FINDINGS, public docstrings and this append-only worklog.
CONTRACT: compliant
Contract requests: §10.3 provides quality_flags only on surveys/detections/habitat, so sites/species/truth changes are report-only. No schema edit requested for this delivery; if row-level provenance is wanted there, Integrator would need to add columns. Required invalid values cannot be retained as null under current schemas; quarantine/drop is the conservative workaround.
Open questions: Brief's real-data orphan/no-detector counts do not survive canonical ID normalization; retain all valid joined rows and report zero rather than force expected counts. SOUTH CAL truth declines slightly rather than being exactly flat; CENTRAL raw detection decreases rather than staying exactly flat. Generated values supersede those approximations. No conflict with interface or ownership; milestones in D-039 differ from the pasted goal, so the earlier pasted deadline governs this delivery.
DEPENDENCIES ADDED: none
KNOWN ISSUES / RISKS: Synthetic data; BLIND truth never accessed. Pooled firmware comparisons are confounded by region/time/effort/modality. Invalid required rows and conflicting keys are counted drops, not imputed. No raw data, artifacts, secrets or AI co-author lines are committed. Existing unrelated .agents/.claude untracked folders are untouched; Nilgiris and open PRs 14/15/20 untouched. Manager merges; never merged by this task.
TIME SPENT: not measured


TASK: Nilgiris rerun on current main / upload check (22 Dec 2026)
BRANCH: data/nilgiris-rerun
STATUS: done
WHAT CHANGED: canopy-docs/runs/nilgiris_rerun.md records commands, timings, cache audit, exact before/after metrics, six uploads covering all five cases, page statuses and owner-specific failures. This file appends the worklog only.
HOW TO RUN: cd /Users/massgethu/sarvamayam-integrator; .venv-core/bin/python -m canopy.pipeline.run --config configs/nilgiris.yaml --available; .venv-core/bin/python -m canopy.pipeline.run --config configs/nilgiris.yaml --force --stages fit,predict,decide,fuse,cluster,evaluate; .venv-core/bin/python -m pytest -q tests/test_contract.py. Exact executed per-stage commands and /tmp helpers are listed in the report.
OUTPUTS: artifacts/nilgiris_v1_prev preserves the six requested old files. Refreshed nilgiris_v1 has 4543 observations (3208 images, 1335 audio), 30597 predictions, 28652 decisions, 4543 whole-file verdicts, 87 clusters/cases (82 BioCLIP, 5 Perch). Six final adhoc upload datasets remain local.
CHOICES: Kept all source/config files unchanged; used train and holdout_val upload examples, not test-based selection. Forced downstream stages after checking source/output dates. Recorded unavailable ecology and open PR 25 rather than merging/fixing them. Full report: [nilgiris_rerun.md](../runs/nilgiris_rerun.md).
RESULTS: Pipeline finished and artifacts match the contract. All five requested cases reported, with d split into photo/audio. Known photo/audio, noise and holdout photo matched expectations; heldout Eudynamys scolopaceus recording was falsely KNOWN Halcyon smyrnensis (confidence 0.9657980326909399). Corrupt JPEG gave clear InferError. All 18 checked final navigation/upload URLs returned HTTP 200 after redirects. Image E9 mean rank 22.043478260869566 -> 21.956521739130434; other requested headline metrics unchanged. Whole-file KNOWN 2091 -> 1717, UNFAMILIAR 1224 -> 1588, NOISE 1226 -> 1226, AMBIGUOUS 2 -> 12.
TESTS: pytest tests/test_contract.py: 44 passed, one sandbox cache-write warning. Explicit validators report contract OK for every available stage. Six forced stages each followed by full dataset contract validation. Browser checks confirmed real results and the damaged-file message. Server port and worker-exit checks show no remaining server/workers.
NOT TESTED: Independent unseen-file accuracy (known uploads reuse train files), model regression suites, ecology, linked fusion, unmerged PR changes, E16. No manual threshold choices or fixes were made.
REVIEW FIRST: canopy/brain/decide.py::decision_rows and fusion_rows.py::_audio_verdict for the false acceptance; Vision PR 25 missing cap; app upload-overview warnings/noise headline and evaluation rendering. Exact outputs, file/functions and owner folders are in the report.
DOCS UPDATED: New run report and append-only Data worklog. No module README/source changed for this check-and-report task.
CONTRACT: compliant for all available stages; ecology intentionally unavailable under --available.
DEPENDENCIES ADDED: none
KNOWN ISSUES / RISKS: False acceptance above; photo cap absent from main (PR 25 open); embedding cache timestamp mismatch caused full CPU re-embedding; app overviews advertise missing clustering even for completed uploads and call pure noise a known match; evaluation page omits per-space/k results. Negative baseline comparisons retained. Runtime timer excluded a clock gap: full initial run is 4228 seconds by UTC timestamps versus 2543.76 runner seconds. No artifacts, data, weights, .env, helpers or source fixes are committed. No merge performed.
TIME SPENT: 74.47017410198848 minutes by report-write time minus rerun log creation timestamp, including the observed clock gap.
TASK: GHO / prospective survey design advice (21 Dec 2026)
BRANCH: data/ghost-design
STATUS: done
WHAT CHANGED: canopy/ghost/design/model.py implements the constant single-season joint psi/p MLE and seeded two-wave power study. rates.py decomposes public aggregate p_detect into nonnegative modality/firmware minute hazards. __init__.py writes the study, ghost controls and numerical recommendation; __main__.py exposes the requested CLI. README.md documents assumptions, config, bands, inference and limits. tests/ghost/test_design.py independently checks likelihood/variance, effort/visits, ghost bias, missing outputs, reproducibility and read-only inputs.
HOW TO RUN: source .venv-core/bin/activate; python -m canopy.ghost.design --config configs/ghost/ghost_v1.yaml; python -m canopy.ghost.design --config configs/ghost/ghost_fixture.yaml. Prerequisite if occupancy is absent: python -m canopy.ghost.run --config configs/ghost/ghost_v1.yaml --stages occupancy (and the fixture equivalent). Public upstream runners were used locally; no private occupancy function imported or edited.
OUTPUTS: artifacts/ghost_v1/survey_design.json and artifacts/ghost_fixture/survey_design.json, plus logs/design.json in each folder. Each study: 48 designs/declines, six tested N values, 300 replicates per cell = 86,400 two-wave replicates. Three ghost-check summaries, each exposing eight matched F1-to-F2 designs and unchanged controls. Artifacts remain Git-ignored. Reads only surveys/detections/occupancy artifacts; their bytes are unchanged.
CHOICES: NNLS fits -log(1-p_detect) against known-response minute exposures, with posterior-psi weights; a positive constant minute hazard links the two bands and guarantees nondecreasing per-visit sensitivity with effort. This uses the published occupancy probabilities rather than importing its detection model or pretending posterior psi is known truth. Missing output and zero/null effort provide no exposure. Closed-form profiling plus SciPy brentq solves the actual joint occupancy likelihood; sufficient-statistic caching/vectorization avoids tens of thousands of generic optimizer calls. Independent SciPy full-likelihood minimization and enumerated expected Fisher information validate it. Expected-information 90% Wald intervals include estimated-p uncertainty; nonidentified/boundary fits count as no detected decline, not dropped simulations. Sites use the permitted reduced grid 10,20,30,40,50,60; no interpolation or forced 80% result. Shared random uniforms across designs and the N=40 ghost check reduce comparison noise. No monotonic smoothing or favorable seed search.
RESULTS: Synthetic organiser ghost_v1, seed 42, psi0=0.5, absolute declines 0.05/0.10/0.20 (percentage points, not relative percentages). No tested scenario reaches 80% empirical power; all sites_needed_80 values are null. Highest power at N=60 is 0.7666666666666667. Best estimated N=40 power at a 0.20 decline is 0.6333333333333333, MC SE 0.02782218672344203. Calibration uses 4,800 occupancy rows and 51,992 known positive-effort detector responses; weighted hazard RMSE 1.055972. Positive-minute median band split: audio 41 min, camera 166 min; representative audio minutes 31/51, camera 119/205.
RECOMMENDATION: No tested design reaches 80% power with at most 60 sites; for a 20 percentage-point decline the best estimated power at 40 sites is 63.3% (Monte Carlo SE 2.8%) using 6 51-minute audio visits per wave with F2. Keep effort and firmware comparable between waves: halving minutes and switching to F2 gives a pooled naive change of -8.8 percentage points for a true -5.0 point change, and firmware choice also requires separate false-detection calibration.
PER-VISIT RATES (minutes, firmware, modality, fitted p_visit; values from JSON):
audio F1 31 min: 0.226340
audio F2 31 min: 0.313031
audio F1 51 min: 0.344388
audio F2 51 min: 0.460819
camera F1 119 min: 0.172670
camera F2 119 min: 0.224797
camera F1 205 min: 0.278583
camera F2 205 min: 0.355092
GHOST CHECK (N=40; equal average across F1 starting designs; independent wave states; no false positives):
decline=0.05: true=-0.050000, naive changed-design=-0.088396, naive unchanged-control=-0.049542
decline=0.1: true=-0.100000, naive changed-design=-0.127333, naive unchanged-control=-0.092729
decline=0.2: true=-0.200000, naive changed-design=-0.205177, naive unchanged-control=-0.179125
TESTS: pytest -q tests/ghost/test_design.py => 8 passed in 3.24s. pytest -q tests/ghost/test_design.py tests/test_contract.py => 51 passed in 4.24s (before final shared-uniform alignment, which passed all eight design tests again). pytest -q -rs --ignore=tests/vision --ignore=tests/audio => 282 passed, 1 skipped (the shared test skips because every upstream stage is now built), one unrelated joblib physical-core warning; 28.46s. python -m canopy.common ghost_v1 and ghost_fixture => contract OK. Both requested design CLIs completed with in=86400 out=48 warnings=0; stage runtimes 0.287s real, 0.269s fixture. Separate cold-process timing audit including interpreter startup: 0.849s real / 0.798s fixture, far below 120s; required JSON fields and scenario dimensions checked, SHA-256 of all three inputs unchanged. Seeded JSON repeats except created_at; study CLI test checks this. Finite site-threshold monotonicity uses a larger test-only decline (0.30) to exercise actual crossings, plus three-Monte-Carlo-SE power tolerances and one-N-grid-step crossing tolerance; production declines are unchanged. No failed implementation/test attempts; initial missing occupancy artifacts were generated via the already-merged public stage.
NOT TESTED: Actual field surveys, detection calibration uncertainty, non-independent waves/sites, false-detection-aware power or small-N interval coverage. Fixture ecological estimates are not used as organiser results. No dashboard integration requested or edited.
REVIEW FIRST: aggregate p_detect hazard decomposition and its residual; conservative boundary treatment; asymptotic interval assumptions; effort band fallback; separation of empirical power from field recommendations.
DOCS UPDATED: canopy/ghost/design/README.md, public docstrings and this append-only entry.
CONTRACT: compliant with task-authorized new survey_design.json; shared schemas, configs, runner and occupancy internals untouched.
CONTRACT REQUESTS: none. The new JSON is written through the existing shared writer and needs no shared schema edit for this task.
Open questions: The user references effort bands in FINDINGS.md, but the current file contains none (searched band/minutes/effort). Cautious documented fallback is modality-specific positive-minute median halves, shared between firmware. N>60 is outside the requested grid, so failure to reach 80% is reported as null rather than guessing required sites. Selection of the empirical highest-power design is noisy; powers and MC SEs are retained and F2 is not recommended without false-detection calibration.
DEPENDENCIES ADDED: none (SciPy already present through core scikit-learn).
KNOWN ISSUES / RISKS: Synthetic planning approximation, not held-out model evaluation or confirmed BLIND trends. No truth tables read. Rates pool species/regions/time; no causal firmware attribution. Posterior rate uncertainty is omitted, Wald intervals can miscover at small N, and both power and ghost simulations assume no false detections. Boundary fits are deliberately conservative. Work touches only the authorized design package, design test and Data worklog; existing untracked .agents/.claude folders left alone. Branch will be pushed for manager review, never merged by this task.
TASK: DAT-02 follow-up / conditional published audio-v2 import (20 Dec 2026)
BRANCH: data/nilgiris-audio-v2
STATUS: partial
WHAT CHANGED: Created an isolated worktree/branch from finished data/nilgiris fa81ab7 after the initially missing audio-v2 release appeared. Pinned its published SHA-256/size and locally computed SHA-1. Configured audio_media_directory for v2's nested table-relative FLAC paths; import_audio_handoff.py and nilgiris.py honor it with v1-compatible default. Tests exercise both layouts and unchanged source metadata. Updated reference recording counts and generated config, preserving the exact heldout lists. Added a six-group metadata conflict summary (diagnostic, no exclusions).
HOW TO RUN: curl --fail --location --retry 2 --connect-timeout 30 --continue-at - --max-filesize 1189779786 --output data/raw/nilgiris_audio_v2_handoff/data-nilgiris-audio-v2.zip https://github.com/MassGethu/Echo/releases/download/data-nilgiris-audio-v2/data-nilgiris-audio-v2.zip ; .venv-core/bin/python -m scripts.data.import_audio_handoff ; .venv-core/bin/python -m scripts.data.nilgiris --size 60 --assemble ; .venv-core/bin/python -m canopy.pipeline.run --config configs/nilgiris.yaml --stages ingest,profile --force
OUTPUTS: Archive 1,189,779,786 bytes, SHA-256 70dd3ce98887904c6c84e4e36424bb962cc4480039d34ce4e56c82610d3f2cc9 matches the published GitHub digest. Locally derived SHA-1 ce3bbefdcdf546319c5ea2d225ebc8ba27abd3b1. 695/695 FLACs fully decoded, all 27 species joined; 3,208 photos + 695 recordings + 1,120 noise clips = 5,023 observations. Source CSV/receipt/media remain ignored. Main and ecology worktrees retain their 215-recording v1 inventory and completed v1 split. Existing approved photo sheet/receipt copied unchanged; no new photo downloads or redraw.
CHOICES: Retained the existing 2 GiB extraction cap and traversal/link/CRC/licence checks. No recordings excluded. Exact heldout species lists unchanged. Six recordist/day groups covering 40 audio clips span both sets; detected before invoking split. Their CSV is a diagnostic, not a no-animal or split-exclusion list. No automatic search, grouping change or split-code edit.
RESULTS: Published inventory imported in full. Ingest/profile warnings=0. Six conflicting groups: Albert Lastukhin 2013-12-09 (11 clips), Albert Lastukhin &amp; Sergei Karpeev 2014-11-13 (8), Jairam Vijayan 2022-09-03 (3), Albert Lastukhin &amp; Sergei Karpeev 2014-11-16 (14), Dilip KG 2015-05-10 (2), bernard Fort 2016-12-28 (2). No recognition metrics computed.
TESTS: .venv-core/bin/python -m pytest -q tests/data/test_nilgiris.py => 37 passed in 0.85s. Ingest/profile command above => 5,023 rows, no warnings. .venv-core/bin/python -m canopy.common nilgiris_v1 => contract OK for existing observations/profile artifacts only; no split artifact exists here. .venv-core/bin/python -m pytest -q --ignore tests/vision => 217 passed, 2 synthetic corrupt-audio warnings in 27.33s. .venv-core/bin/python -m scripts.data.nilgiris --size 60 --audit => errors=[]; exit 1 only for accepted photo shortages. git diff --check passed. First real import failed because the v1-only path added audio twice; fixed by configurable source directory. The first focused-test run then had 35 passed/1 failed because a v1 fixture inherited the v2 directory setting; parameterized both layouts and reran successfully.
NOT TESTED: A completed v2 split, original-WAV/FLAC sample equivalence, model inference/calibration. The inherited committed v1 split CSV is not valid for v2 and was not represented as a regenerated result.
REVIEW FIRST: Configured media-directory handling, archive fingerprint, metadata group conflict summary. Manager policy needed for the six groups before a v2 split can run.
DOCS UPDATED: scripts/data/README.md and NILGIRIS.md; importer docstring.
CONTRACT: existing artifacts compliant; split not produced due metadata preflight conflict.
DEPENDENCIES ADDED: none
KNOWN ISSUES / RISKS: Import complete, split blocked as described. This branch depends on PR 12 and must merge after it. No SmartWilds or Kenya media downloaded.
TIME SPENT: not measured


TASK: DAT-02 / PR 20 ready with approved smaller-side audio exclusions (20 Dec 2026)
BRANCH: data/nilgiris-audio-v2
STATUS: done
WHAT CHANGED: Ran git fetch origin and merged origin/main at eb60208. scripts/data/nilgiris.py adds pure derive_audio_exclusions using the unchanged audio_session_id grouping: in each cross-heldout recordist/day group, count recordings on each side, drop the smaller side, and drop holdout_val on ties. Wrote the exact derived eight to configs/reference/nilgiris_audio_exclusions.csv (record_id,species,reason), separate from all photo lists. Assembly applies this configured audio-only list, checks canonical species, and moves old normalized copies under audio_quarantine outside ingest globs. Updated reference recording counts and committed the rebuilt configs/splits/nilgiris_v1_splits.csv. Tests cover smaller-val, smaller-test, tie, known-species retention, day/fallback boundaries, exact approved IDs, both source layouts, preservation of downloaded originals and idempotent exclusion on rebuild.
HOW TO RUN:
- .venv-core/bin/python -m scripts.data.nilgiris --size 60 --assemble
- .venv-core/bin/python -m canopy.pipeline.run --config configs/nilgiris.yaml --stages ingest,profile,split --force
- .venv-core/bin/python -m canopy.common nilgiris_v1
- .venv-core/bin/python -m pytest -q --ignore tests/vision
HOW DERIVED: Read the 695 source CSV rows from settings.audio_tables, called derive_audio_exclusions(rows, settings), and compared the returned record_id/species map and length against Aadarsh's eight before calling write_csv(settings.audio_exclusions, drops). The comparison was an exact match; no different list or stop condition occurred. Re-deriving from the saved pre-exclusion inventory returned the same eight.
OUTPUTS: 3,208 photos + 687 wildlife recordings + 1,120 noise clips = 5,015 observations and split rows. All 695 downloaded release audio files still exist. All eight previous normalized copies remain under excluded_audio/ with SHA-1s matching their original manifest; none remains inside the ingest audio globs. CSVs/manifests/coverage/reference counts now describe the retained 687. Asian Koel recording_count=35; Indian Peafowl recording_count=22. Data/artifacts/source archive remain ignored.
CHOICES: Aadarsh explicitly approved smaller heldout side by recording count, tie to holdout_val; known-species recordings are not counted towards a side or dropped by this rule. No models or model stages run. No split-code, grouping or heldout-list changes. The six-group/40-recording CSV remains a pre-exclusion diagnostic, not a list of 40 removals.
RESULTS: Derived exactly 8, all holdout_val: Eudynamys scolopaceus 163890, 208590, 208905, 241381, 393239; Pavo cristatus 208672, 208916, 747070. Disjoint mode, zero ingest/profile/split warnings, 4,102 groups. Both source session groups and actual split group_id checks found zero cross-heldout groups. Both heldout lists and group_priority match their pre-edit Git baseline; each retained audio session_id matches its pre-exclusion value. The unchanged splitter excludes 237 mixed-group companions (123 audio, 114 photos), separate from the eight inventory drops. No recognition metrics computed.
SPLIT COUNTS (photos / wildlife audio / noise audio): train 1179/204/669; val 397/68/217; test 382/69/234; holdout_val 600/101/0; holdout_test 536/122/0; excluded 114/123/0. Train known coverage: 40 image species, 18 audio species.
TESTS: .venv-core/bin/python -m pytest -q tests/data/test_nilgiris.py => 41 passed in 0.77s. Assemble => photos=3208, wildlife_audio=687, noise_files=1120, config=PASS. Required pipeline command => all three stages completed, 5,015 rows, warnings=0. Required common command => artifacts/nilgiris_v1: contract OK. Required full core command => 221 passed, 2 synthetic corrupt-audio PySoundFile/audioread warnings in 21.86s. .venv-core/bin/python -m scripts.data.nilgiris --size 60 --audit => errors=[]; exit 1 only for the accepted photo shortages. git diff --check passed. No failed implementation/test attempts in this task.
NOT TESTED: Model inference/calibration, expert species identification, original-WAV/FLAC PCM equivalence, cold full-media rebuild. No accuracy or ecological-probability claim.
REVIEW FIRST: derive_audio_exclusions, separate audio exclusion CSV, stale normalized-file quarantine, updated reference counts and new split CSV.
DOCS UPDATED: scripts/data/README.md, NILGIRIS.md, helper docstring, Data worklog. Earlier blocked import entry is superseded by this completed handoff.
CONTRACT: compliant
DEPENDENCIES ADDED: none
KNOWN ISSUES / RISKS: Accepted photo shortages and opportunistic-source/domain limits remain. Approved seed-44 photo sheet/sample JSON remain byte-identical (SHA-1s 492061c31ce1018a210ba78b14f50534577a1722 and c4bba8b7dc1cef151167c7cc9911c1af90ad2760); Aadarsh's visible-animal approval remains valid. No raw data/artifacts/cache/secrets committed, no rebase/force-push/main merge, no SmartWilds or Kenya media downloaded. PR 20 ready: https://github.com/MassGethu/Echo/pull/20
TASK: DAT-04 / completed one-worker own-record verification after DAT-02 (20 Dec 2026)
BRANCH: data/ecology
STATUS: done
WHAT CHANGED: Merged origin/main at 744bae4 and finished data/nilgiris fa81ab7 at 0444139. Resolved only the expected Data worklog conflict by keeping both histories. Refreshed ignored observations/splits/summary/profile from the finished DAT-02 worktree; existing raw Nilgiris media is available locally without committing it. counts.Client now stops all further network work immediately on HTTP 429, without retrying that status; other transient errors keep the existing three-attempt limit. Own-ledger resume verifies prior checkpoint IDs first against response cache (checkpoint values are never trusted) and preserves successful completed verifications even if an error future is yielded first. Added regression tests for both behaviors.
HOW TO RUN: .venv-core/bin/python -m canopy.ecology.counts --settings data/ecology/own_single_worker.yaml --own-only --observations artifacts/nilgiris_v1/observations.parquet ; .venv-core/bin/python -m canopy.ecology.stage --config configs/nilgiris.yaml --force ; .venv-core/bin/python -m canopy.common nilgiris_v1 ; .venv-core/bin/python -m pytest -q --ignore tests/vision
OUTPUTS: data/ecology/own_records.csv has all 3,208 current photo provenance IDs, membership_verified=true and included=true, no duplicate IDs. Successful one-worker resume returned own_records=3208; HTTP 429 did NOT recur. Cached responses remained within the unchanged 64 MiB cap: 6,576 files, 48,596,362 bytes (per-response cap 4 MiB). Raw cache/private ledger remain ignored.
CHOICES: Used the existing one-worker sidecar and bounded cache, with no new network attempt after any hypothetical 429. Verification completed, so the requested train-only fallback was not needed. Kept all DAT-02 holdout lists/split code unchanged. Audio-v2 was imported separately in data/nilgiris-audio-v2/PR 20; this ecology run still uses the finished 215-recording audio-v1 dataset and valid 4,543-row split.
RESULTS: DECONTAMINATED PUBLIC COUNTS PLUS TRAIN GROUPS, NOT TRAIN-ONLY FALLBACK. All 3,208 counted own records removed before fitting. Stage input 4,543 observations; output 131,760 eco_scores rows, 4.342 s. Single logged warning: Removed 3208 counted own GBIF records; verified 3208 provenance IDs before fitting. No provenance-incomplete or fallback warning. No recognition metrics computed.
TESTS: .venv-core/bin/python -m pytest -q tests/ecology => 14 passed in 0.68s. .venv-core/bin/python -m pytest -q tests/ecology tests/data => 54 passed in 0.54s. Stage command above completed. .venv-core/bin/python -m canopy.common nilgiris_v1 => contract OK. .venv-core/bin/python -m pytest -q --ignore tests/vision => 229 passed in 27.04s. git diff --check passed. HTTP 429 stopping was exercised by fixture, not triggered by the successful real-data resume.
NOT TESTED: Cold full API-cache rebuild, ecology calibration/biological accuracy, model inference or downstream recognition/category metrics. Real external rate-limit behavior did not recur during this run; stop behavior is regression-tested.
REVIEW FIRST: immediate rate-limit stop, completion harvesting/checkpoint ordering, and full-ledger public-count removal evidence.
DOCS UPDATED: canopy/ecology/README.md; Data worklog.
CONTRACT: compliant
DEPENDENCIES ADDED: none
KNOWN ISSUES / RISKS: Counts remain opportunistic context evidence, not calibrated occurrence probabilities. PR 14 depends on finished DAT-02 PR 12 and must merge second. No raw data, artifacts, cache, ledger or review receipt committed. No merge into main, no rebase, no force-push; no SmartWilds/ Kenya media downloaded. PR: https://github.com/MassGethu/Echo/pull/14
TIME SPENT: not measured
