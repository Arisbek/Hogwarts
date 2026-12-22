import json
import time
from collections import Counter

from grader.config import QUESTIONS, ROOT
from grader.page import BadPhoto
from grader.reader import decode, read_sheet

SAMPLES = ROOT / "samples"


def main():
    confusion = Counter()
    correct = total = 0
    for path in sorted((SAMPLES / "good").glob("*.jpg")):
        truth = json.loads((SAMPLES / "truth" / f"{path.stem}.json").read_text())
        start = time.perf_counter()
        try:
            result = read_sheet(decode(path.read_bytes()))
        except BadPhoto as error:
            print(f"{path.stem} {truth['condition']:14} REJECTED: {error}")
            continue
        seconds = time.perf_counter() - start
        wrong = []
        for q, t, a in zip(QUESTIONS, truth["questions"], result["answers"]):
            confusion[t["state"], a["state"]] += 1
            if (t["state"], t["answer"]) != (a["state"], a["answer"]):
                wrong.append((q.block + 1, q.number, t["kind"], a["marks"], a["fills"], [s for s in a["shapes"] if s]))
        total += 150
        correct += 150 - len(wrong)
        print(f"{path.stem} {truth['condition']:14} {150 - len(wrong)}/150  circles {result['circles_found']:.0%}  {seconds:.1f} s")
        for item in wrong:
            print("   ", *item)
    print(f"\nState and option correct: {correct}/{total}")
    for pair, count in sorted(confusion.items()):
        print(f"  {pair[0]:9} read as {pair[1]:9} {count}")
    print("\nBad photos")
    for path in sorted((SAMPLES / "bad").glob("*.jpg")):
        try:
            read_sheet(decode(path.read_bytes()))
            print(f"  {path.stem:9} NOT REJECTED")
        except BadPhoto as error:
            print(f"  {path.stem:9} {error}")


if __name__ == "__main__":
    main()
