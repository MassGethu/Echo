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

TASK: DAT-03 / TW06 corrected tables and download proposal
BRANCH: data/smartwilds
STATUS: partial
WHAT CHANGED: scripts/data/smartwilds.py and smartwilds_sources.yaml pin corrected metadata and produce availability groups with a bounded media proposal; configs/reference/smartwilds_tw06_summary.csv stores aggregate results; SMARTWILDS.md records limits and Kenya mapping proposal.
HOW TO RUN: .venv-core/bin/python -m scripts.data.smartwilds --fetch-tables (fetches metadata only); .venv-core/bin/python -m scripts.data.smartwilds (executed against locally downloaded, SHA-1-verified pinned tables).
OUTPUTS: data/raw/smartwilds_tw06_plan/{groups.csv,proposal_groups.csv,proposal_media.json,summary.json}; 8,352 fixed five-minute campaign slots, 80 proposed groups, 1,146 proposed files. Raw tables and plans ignored, not committed.
CHOICES: Pinned ABC-Center/smartwilds_metadata revision 4aa375975186c7045e82ab61f11acfbc110e6ae6 (release build 2026-10-22; camera/merged update 2026-11-08). Corrected camera clocks, published coordinates, America/New_York local clocks converted to UTC, site code + campaign, fixed half-open 300-second slots. Use file start/capture times only; do not guess WAV duration or widen the window. Neither is no listed media, not confirmed absence. Source bounds are inclusive campaign dates, including possible downtime.
RESULTS: Both-modality site/time candidates 123; audio only 427; camera only 1,619; neither 6,183. June has zero both-modality candidates. Proposal has 20 per category and 4,256,880,228 bytes, below the 5,000,000,000-byte cap; full inventory 116,272,775,933 bytes; unknown file sizes 0. All 40,907 CT04 images have medium clock confidence; CT05 has 84 high. Excluded 35 non-released-recording audio inventory rows. August camera/recorder published coordinates differ by 997.6368520849999 m, so zero VERIFIED linked groups (fewer than 20); candidates remain provisional pending manager review.
TESTS: .venv-core/bin/python -m pytest -q tests/data/test_smartwilds.py tests/test_contract.py => 33 passed in 2.47s. .venv-core/bin/python -m pytest -q --ignore tests/vision => 161 passed in 18.31s. git diff --check passed. Real planner ran twice successfully.
NOT TESTED: Media availability/download/decoding, five human-inspected groups, true individual linkage, Kenya label conversion or metrics. No media downloaded.
REVIEW FIRST: SMARTWILDS.md table and coordinate blocker; proposal_groups.csv local artifact; proposed Kenya window-level sidecar semantics.
DOCS UPDATED: scripts/data/README.md, scripts/data/SMARTWILDS.md; public function docstrings.
CONTRACT: compliant tables-only work; proposed Kenya multi-label sidecar needs manager decision before implementation.
DEPENDENCIES ADDED: none
KNOWN ISSUES / RISKS: Published location disagreement and reconstructed camera clocks prevent verified linkage. Manifest inclusion is not proof of public media release. BirdNET/most camera labels are model evidence, not ground truth. Kenya labels are call centres and incomplete for faint calls; recommend centre-in-window species sets, keeping unannotated windows unlabelled, after model-defined window/hop are known. No conversion yet.
TIME SPENT: not measured
