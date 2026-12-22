# Demo script (5 minutes)

Main mission about 4 minutes, Ghost Population about 1. Every number here is on the Evaluation or Ghost pages.

## Before you start

1. On the Mac that holds the results, from `~/sarvamayam-integrator`:
   `.venv-core/bin/python app/manage.py runserver 127.0.0.1:8123 --noreload`
2. Open http://127.0.0.1:8123/nilgiris_v1/upload/ and upload one file. This loads the models. Do it 5 minutes early.
3. Demo files are in `data/demo/` (not in Git). Each took 1 to 3 seconds once the models were loaded.
4. Open these tabs in order: Check a file, `/nilgiris_v1/map/?space=bioclip&case=bioclip-019`, Evaluation, `/ghost/`.
5. Turn on Do Not Disturb, set the browser to full screen and test the sound.

If a live upload fails, open the same file under "Checked before". If the app fails, play the backup video.

## Script

| Time | Show | Say |
|---|---|---|
| 0:00 | Overview | "Forest cameras and microphones collect far more than people can check. Most AI tools always name a species, even when they have never seen the animal. Canopy says when it doesn't know. This is 3,208 photos and 1,807 recordings." |
| 0:30 | Upload `1_tiger.jpg` | "A tiger. Known, with the reasons shown." |
| 0:50 | Upload `2_wild_dog.jpg` | "A wild dog. We kept this species out of training on purpose. Canopy does not guess. It says: unfamiliar to our reference set." |
| 1:20 | Upload `3_helicopter.wav`, then `4_kingfisher.flac` and press Play | "It works on sound too. This is a helicopter, so it is noise. This is a white-throated kingfisher, and the yellow band shows the part it is judging." |
| 1:55 | `/nilgiris_v1/inspector/186960dec08879fe_i01/` | "When the evidence is too weak, as in this night photo, it says it is unsure." |
| 2:10 | Map, case `bioclip-019` | "Remember the wild dog? Canopy groups unfamiliar detections by how alike they are. This group has 90 detections from 54 sources. It was never taught this animal. We checked the hidden labels afterwards: all 90 are wild dogs. A ranger can name the group or set it aside, with a reason." |
| 3:00 | Evaluation: E2, then E13 at the bottom | "On unfamiliar photos, it wrongly claims a known species 5.2% of the time. The usual confidence method does so 15.7% of the time. Was that a lucky split? We hid every species in turn, over five rounds: 5.8% against 21.9%. The cost is that it turns away more known animals: it accepts 60%, against 73%." |
| 3:35 | Evaluation, few-shot table, open "By species" for 1 and 5 photo examples | "It can learn from a few examples. In our tests, one example photo was enough to recognise 75% of wild dog detections, and five took it to 80%. A harder one, a frog, went from 28% to 66%." |
| 3:55 | Ghost Population | "The bonus challenge: are animals disappearing, or did the survey change? In the South, detections look 13 points higher than they would if the survey had not changed. When we call a loss real we are right 79% of the time, against 39% for raw counts." |
| 4:20 | Data quality, then Field plan | "We checked against sites with known answers. When we call a loss real, we are right 74% of the time, against 39% for the raw counts. The plan then picks which sites to visit within the budget." |
| 4:45 | Overview | "Canopy names what it knows, admits what it doesn't, and shows people where to look next." |

## Likely questions

- **Why is your overall accuracy lower than the baseline?** "Our accuracy counts every 'I don't know' as wrong. The baseline always names something. In a forest, a false name costs more than a second look."
- **Does the baseline ever win?** "Yes. It is better on FPR at 95% TPR for both, slightly better on AUROC for sound and on macro-F1 for photos, and it accepts more known animals. The page shows all of it."
- **How good is sound?** "It wrongly accepts 18.9% of unfamiliar sounds, against 29.7% for the baseline. When it names a species, it is right 95.8% of the time. Over the five rounds it wrongly accepted 5.1% on average, against 12.0%. Its sound groups are less reliable than its photo groups."
- **Two animals calling at once?** "Weak. We found both species in 16 of 100 mixed clips, and at least one in 84. Always naming one species finds at least one in 94, but never both."
- **Did you tune on the test data?** "No. Every threshold was chosen on separate validation data. The tiger and the wild dogs are all from the test data."
- **Is the uploaded wild dog also in that group?** "It comes from the same test data, so yes, it may be. None of those photos were used for training."
- **Had the model really never seen a wild dog?** "Our classifier, thresholds and groups never saw its label. The public models we build on may have seen the species in their own training. We say so in the README and on the Evaluation page."
- **Did you find a new species?** "No, and we do not claim that. Unfamiliar means it is not in our reference set."
- **Does naming a group teach the model?** "Not yet. It records the decision and the reason. We measured learning from a few examples separately, and it is not connected to this button."
- **Is the Ghost data real?** "No, it is the organisers' synthetic survey. Our ranges held the true value in 55 of 60 region and wave checks. The North is our weakest region: we still make its decline look larger than it is."

## Do not say or show

- "New species", "discovered a species", or any number that is not on a page.
- Anything about blurred or partly hidden photos. We did not test that.
- Red-vented bulbul (*Pycnonotus cafer*) sounds or house sparrow (*Passer domesticus*) photos: some are judged wrongly.
- `6_bear_at_night.jpg` as the "unsure" example. The upload opens another box in the photo and names a sloth bear, which is right. For "unsure", use the Inspector link above.
- Results from uploads made before 22 Dec 15:20. They used the older model. Upload the file again.

## Backup video

Record the script once with the screen recorder at 1440 x 900, with sound. Watch it back, and keep a copy on a second laptop and a USB stick.
