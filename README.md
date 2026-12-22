# Canopy

**Wildlife AI that says when it doesn't know.** Built for Ooty Hacks 2026, Mission 02 "Beyond the Canopy".

Forest cameras and microphones collect far more than people can check. Most AI tools always name a species, even one they were never taught. Canopy reads photos and sound and gives one of four answers: **known** (with the species), **unfamiliar to our reference set**, **noise**, or **unsure**. It then groups the unfamiliar ones, so a ranger sees a pattern to investigate instead of thousands of odd files.

![A wild dog, a species kept out of training, is marked unfamiliar instead of being given a wrong name](docs/img/wild-dog.jpg)

*Canopy was never taught wild dogs. It does not guess. Below, it has grouped 90 unfamiliar detections from 54 sources by itself. Checking the hidden labels afterwards showed that all 90 are wild dogs.*

![The discovery map with the wild dog group open](docs/img/map.jpg)

## Results

Tested on Nilgiris species: 3,208 photos and 1,807 recordings. Whole species were hidden from training to see how Canopy treats animals it has never met. The baseline is the usual method, trusting the model's confidence.

| Main test (10 hidden species) | Photos: Canopy | Photos: baseline | Sound: Canopy | Sound: baseline |
|---|---|---|---|---|
| Unfamiliar animals wrongly called known (lower is better) | **5.2%** | 15.7% | **18.9%** | 29.7% |
| Right species, when it names one | **98.3%** | 96.0% | **95.8%** | 93.0% |
| Known animals accepted as known | 60.0% | **72.6%** | 68.2% | **74.1%** |
| AUROC, known against unfamiliar | **0.818** | 0.811 | 0.801 | **0.811** |
| Purity of the groups it finds | 99.3% | | 96.5% | |

**Is that one lucky split?** We repeated everything five times, so that every species with enough files was hidden once:

| Mean of five folds | Photos: Canopy | Photos: baseline | Sound: Canopy | Sound: baseline |
|---|---|---|---|---|
| Unfamiliar animals wrongly called known | **5.8%** | 21.9% | **5.1%** | 12.0% |
| Right species, when it names one | **99.4%** | 97.5% | **96.7%** | 94.3% |

**The trade-off:** Canopy is careful, so it turns away more known animals than the baseline does. In a forest survey, a false name costs more than a second look.

Every number comes from evaluation code and is shown on the app's Evaluation page, including the ones where the baseline wins. Thresholds and settings were chosen on validation data, never on the test data.

## How it works

```text
photos, recordings, tables
  -> clean and check files, remove duplicates
  -> split by session, with whole species hidden
  -> photos: MegaDetector finds animals, BioCLIP 2 describes them
     sound:  Perch 2.0 describes each few seconds
  -> gates: quality -> noise -> species probability, margin and distance
  -> known / unfamiliar / noise / unsure, with the reasons
  -> group the unfamiliar ones and rank the groups for people to review
```

- **Explained:** each verdict shows the checks it went through, their limits and the closest known examples.
- **Learns from a few examples:** in tests, five example photos were enough to recognise 80% of wild dog detections.
- **Works offline** on a laptop CPU. No cloud, no paid API.

![A white-throated kingfisher recording recognised, with the sound strip and the checks](docs/img/sound.jpg)

## Bonus challenge: The Ghost Population

Are animals disappearing, or did the survey change? Canopy corrects the organisers' synthetic survey for effort and detector changes, then plans which sites to visit within the budget.

- When it calls a loss real, it is right **79%** of the time, against **39%** for raw counts. It also finds more of the real losses: 59% against 55%.
- It links the four survey waves: a species present in one wave usually still is in the next. That cut the error in its presence estimates by about a third.
- Its ranges held the true value in **55 of 60** region and wave checks.

![Raw detections against corrected presence for three regions](docs/img/ghost.jpg)

## Slides

[Slides as PDF](docs/slides/canopy.pdf) · [PowerPoint with speaker notes](docs/slides/canopy.pptx)

## Try it

Needs Python 3.11. This runs the app on small sample data, with made-up decisions that are clearly marked.

```bash
git clone https://github.com/MassGethu/Echo.git canopy && cd canopy
python3.11 -m venv .venv-core
.venv-core/bin/pip install -r requirements-core.txt
.venv-core/bin/python -m scripts.data.make_smoke
.venv-core/bin/python app/make_sample.py
.venv-core/bin/python -m tests.fixtures.ghost.make_artifacts
.venv-core/bin/python app/manage.py migrate
.venv-core/bin/python app/manage.py runserver
```

Open http://127.0.0.1:8000/sample/ and http://127.0.0.1:8000/ghost/. The full Nilgiris results are not in the repository, because of their size and the media licences. Checking your own file also needs the model environments: see [app/README.md](app/README.md), [canopy/vision/README.md](canopy/vision/README.md) and [canopy/audio/README.md](canopy/audio/README.md).

**Reproduce the numbers** once the data is built ([scripts/data/NILGIRIS.md](scripts/data/NILGIRIS.md)):

```bash
.venv-core/bin/python -m canopy.pipeline.run --config configs/nilgiris.yaml
for i in 0 1 2 3 4; do .venv-core/bin/python -m canopy.evaluation.rotate --config configs/nilgiris.yaml --index $i; done
.venv-core/bin/python -m canopy.evaluation.rotate --config configs/nilgiris.yaml --summarise
.venv-core/bin/python -m canopy.evaluation.stage --config configs/nilgiris.yaml
```

**Tests:** `.venv-core/bin/python -m pytest -q --ignore=tests/vision --ignore=tests/audio`

## What it can't do yet

- "Never taught" means our classifier, thresholds and groups never saw the species' labels. The public models underneath (BioCLIP 2, Perch 2.0) may have met it in their own training, so a species new to them could be harder.
- Two animals calling at once: it found both in 16 of 100 mixed clips.
- Sound groups are less reliable than photo groups. Agreement with the true species ranged from 0.09 to 0.82 (ARI) over the five folds.
- Photos and recordings come from different events, so evidence from the two is not combined for the same animal.
- Blurred, dark or partly hidden photos were not tested separately.
- Naming a group records a person's decision. It does not retrain the model.
- "Unfamiliar" means not in our reference set. It never means a new species.

## Where things are

| Folder | What it holds |
|---|---|
| `canopy/` | The pipeline: ingest, split, audio, vision, decisions, groups, evaluation, and `ghost/` |
| `app/` | The Django app |
| `configs/` | Dataset settings, including every chosen value |
| `canopy-docs/` | [Design](canopy-docs/CONTEXT.md), [file formats](canopy-docs/CONTRACT.md), [evaluation plan](canopy-docs/EVALUATION.md), [decisions and why](canopy-docs/DECISIONS.md), [demo script](canopy-docs/demo.md), work logs |
| `tests/` | Tests, also run by GitHub Actions |

## Team

Aadarsh, Aryan, Prachi and Vani.

## Credits

Photos: iNaturalist through GBIF. Recordings: Xeno-canto. Noise: ESC-50. Models: MegaDetector V6, BioCLIP 2, DINOv2 and Perch 2.0. More in [REFERENCES.md](canopy-docs/REFERENCES.md).
Shown above: wild dog photo by Royle Safaris; group photos by Manuel Ruedi, KARTHIKEYAN R and Bijoy Venugopal (all CC BY-NC 4.0); kingfisher recording XC537773 by Sathyan Meppayur (CC BY-NC-SA 4.0).
