# app: the Canopy dashboard

Django, plain CSS and JavaScript, no build step. Works offline. Look: D-032.

```bash
.venv-core/bin/python app/make_sample.py          # sample data; needs data/smoke/
.venv-core/bin/python app/manage.py migrate       # once
.venv-core/bin/python app/manage.py runserver     # http://127.0.0.1:8000/sample/
```

Each valid `configs/*.yaml` is a dataset at `/<dataset_id>/`. A page whose files do not exist yet names the stage it waits for.

| Page | Reads |
|---|---|
| Overview | observations, decisions, `cases.json` |
| Inspector | the raw file, its windows or detections, decision, nearest examples |
| Discovery map | clusters, decisions, `cases.json` |
| Evaluation | `eval.json` only |

| File | Does |
|---|---|
| `explorer/store.py` | the only code that reads artifacts |
| `explorer/media.py` | spectrograms, WAV clips, photo crops, made on request |
| `explorer/views.py` | pages, confirm, set aside, undo |
| `explorer/models.py` | `CaseAction`: each decision with its reason and time, in `actions.sqlite3` (not in Git) |
| `explorer/static/explorer/map.js` | draws the map: known species are hills, noise is water, unconfirmed cases are blank |
| `make_sample.py` | **made-up decisions** on the real smoke files, dataset `sample` |

Rules:
- The browser sends unit ids, never file paths. `Dataset.media_path` refuses anything outside the dataset's folder.
- `artifacts/<id>/FIXTURE.json` puts a red notice on every page. Never report a number from such a dataset.
- Confirming a pattern records a person's decision. It does not teach the models anything yet.
- It is a local tool with no login. Do not put it on a public address.

Not built: upload to verdict (needs INT-04 `infer_file`), few-shot learning, evaluation plots.

Fonts are in `explorer/static/explorer/fonts/`, from Google Fonts under the SIL Open Font Licence (texts beside them).
