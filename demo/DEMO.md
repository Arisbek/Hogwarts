# 5-minute demo

## Before class
1. `cd ~/ort-grader && ./run.sh`
2. Open http://localhost:8000 and the slides.
3. Phone: open the `Phone:` address that `run.sh` prints. If the campus Wi-Fi blocks it, connect the laptop to the phone's hotspot and restart `run.sh`.
4. Bring one sheet printed from `blank-sheet.pdf` at 100% scale, filled in by hand, and something dark to put it on.

If anything fails, show the pictures in `demo/backup`.

## Script
| Time | Show | Say |
|---|---|---|
| 0:00 | Slide 1 | I'm Arisbek. One ORT sheet takes about 20 minutes to grade by hand. My system does it from a phone photo. |
| 0:30 | Choose `samples/answer_key.xlsx` | The teacher uploads the answer key or types it in. Nothing is saved; the app only reads the files. |
| 0:50 | Choose all of `samples/good` and `samples/bad/blurred.jpg`, press Проверить | These are computer-generated test photos: at an angle, in shadow, upside down. Each takes about a second. |
| 1:20 | Results table | Five block scores and a total. The blurred photo gets a retake request, never a score. |
| 1:45 | Открыть on A-102, tabs 1, 2, 3 | It finds the four corners of the A4 page, straightens it and converts it to black and white. The name area is hidden. |
| 2:20 | Math part 2, question 31 | A filled circle and a filled square. The square is the correction, so the answer is Д. These are the measured values. |
| 2:50 | A question in the Не засчитано list | Invalid marks count as wrong, as on the real test, and the reason is shown so the teacher can check the paper. |
| 3:15 | Photograph the hand-filled sheet with the phone | The same thing with a real sheet. |
| 3:50 | Скачать Excel | Results for the whole group. This is the only copy, because the app keeps nothing. |
| 4:00 | Slide 2 | Architecture, stack and what is tested. |
| 4:35 | Slide 3 | Next steps and AI tools used. |

Only do the 3:15 step live if it worked several times in rehearsal.

## Likely questions
**How do you find the page?** Canny edges, then the largest contour that simplifies to four corners. A perspective transform maps the corners to A4. (`grader/page.py`)

**What if the print is shifted or the paper is bent?** The Hough transform finds the printed circles. I compare them with the known layout, correct the shift, then fit a smooth cubic correction for the bend. If too few circles match, the photo is rejected.

**How do you tell a circle from a square?** Extent is the mark's area divided by its bounding rectangle: about 0.79 for a circle and 1.0 for a square. On the samples circles gave 0.77 to 0.84 and squares 0.91 to 0.96, so the limit is 0.87. Circularity and aspect ratio reject other shapes. (`grader/marks.py`)

**Why adaptive thresholding?** One global threshold fails when half the page is in shadow. The adaptive one compares each pixel with its neighborhood.

**Why no machine learning?** The form is fixed, there is no labeled data, and every decision must be explainable to a student.

**How accurate is it?** 898 of 900 questions on 6 generated photos. That shows the pipeline works; it is not the final accuracy. The real evaluation uses hand-filled sheets in April.

**What changed since the proposal?** The sheet has no block frames, so I detect the A4 page instead. I also dropped the masking of printed outlines, because the rings on this sheet are so thick that masking removed about half of each filled mark.

**What if the form changes?** Replace `template.png` with the new blank sheet and run `tools.measure_layout`. It works while the question structure stays the same.

**Where is the data stored?** Nowhere. Photos and the key are graded in memory and the results page is the only output. The teacher downloads Excel to keep the scores. Storage comes later, once the scanner is in place.

## Commands
- `.venv/bin/python -m pytest -q`: run the tests
- `.venv/bin/python -m tools.check_samples`: accuracy on the samples
- `.venv/bin/python -m tools.make_samples`: regenerate the samples
- `.venv/bin/python -m tools.measure_layout`: measure the blank sheet
