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
