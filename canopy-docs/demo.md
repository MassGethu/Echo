# Demo script (5 minutes)

Main mission about 4 minutes, Ghost Population about 1. Every number here is on the Evaluation or Ghost pages.

## Before you start

1. On the Mac that holds the results, from `~/sarvamayam-integrator`:
   `.venv-core/bin/python app/manage.py runserver 127.0.0.1:8123 --noreload`
2. Open http://127.0.0.1:8123/nilgiris_v1/upload/ and upload one file. This loads the models. Do it 5 minutes early.
3. Demo files are in `data/demo/` (not in Git). Each took 1 to 3 seconds once the models were loaded.
4. Open these tabs in order: Check a file, `/nilgiris_v1/map/?space=bioclip&case=bioclip-023`, Evaluation, `/ghost/`.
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
| 2:10 | Map, case `bioclip-023` | "Unfamiliar detections are grouped by how alike they are. This group has 35 detections from 21 sources. Canopy was never taught this animal. We checked the hidden labels afterwards: all 35 are the same frog species. A ranger can name the group or set it aside, with a reason." |
| 3:00 | Evaluation, scroll slowly | "On unfamiliar photos, it wrongly claims a known species 3.5% of the time. The usual confidence method does so 14.1% of the time. When it names a species in a photo, it is right 97.6% of the time. The cost is that it turns away more known animals: it accepts 58%, against 71%." |
| 3:35 | Evaluation, few-shot table, open "By species" for 1 and 5 photo examples | "It can learn from a few examples. In our tests, one example photo was enough to recognise 69% of wild dog detections, and five took it to 80%. The frog is harder: 13% with one, 53% with five." |
| 3:55 | Ghost Population | "The bonus challenge: are animals disappearing, or did the survey change? In the South, detections look 14 points higher than they would if the survey had not changed." |
| 4:20 | Data quality, then Field plan | "We checked against sites with known answers. When we call a loss real, we are right 74% of the time, against 39% for the raw counts. The plan then picks which sites to visit within the budget." |
| 4:45 | Overview | "Canopy names what it knows, admits what it doesn't, and shows people where to look next." |

## Likely questions

- **Why is your overall accuracy lower than the baseline?** "Our accuracy counts every 'I don't know' as wrong. The baseline always names something. In a forest, a false name costs more than a second look."
- **Does the baseline ever win?** "Yes. It is better on FPR at 95% TPR for both photos and sound, and slightly better on AUROC for sound. The page shows all of it."
- **How good is sound?** "It wrongly accepts 18.9% of unfamiliar sounds, against 29.7% for the baseline. When it names a species, it is right 95.8% of the time."
- **Two animals calling at once?** "Weak. We found both species in 16 of 100 mixed clips, and at least one in 84. Always naming one species finds at least one in 94, but never both."
- **Did you tune on the test data?** "No. Every threshold was chosen on separate validation data. The tiger, the wild dog and the frog group are all from the test data."
- **Did you find a new species?** "No, and we do not claim that. Unfamiliar means it is not in our reference set."
- **Does naming a group teach the model?** "Not yet. It records the decision and the reason. We measured learning from a few examples separately, and it is not connected to this button."
- **Is the Ghost data real?** "No, it is the organisers' synthetic survey. Our ranges held the true value in 53 of 60 region and wave checks. In the North, our correction is only about as good as the raw counts."

## Do not say or show

- "New species", "discovered a species", or any number that is not on a page.
- Anything about blurred or partly hidden photos. We did not test that.
- Red-vented bulbul (*Pycnonotus cafer*) sounds or house sparrow (*Passer domesticus*) photos: some are judged wrongly.
- `6_bear_at_night.jpg` as an upload. The upload opens a different box, marked unfamiliar. Use the Inspector link above.

## Backup video

Record the script once with the screen recorder at 1440 x 900, with sound. Watch it back, and keep a copy on a second laptop and a USB stick.
