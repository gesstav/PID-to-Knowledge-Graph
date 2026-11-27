import json
import os
import time
from concurrent.futures import ProcessPoolExecutor, as_completed


def page_ocr(n):
    from rapidocr_onnxruntime import RapidOCR

    ocr = RapidOCR()
    base = f"work/U-32/rebuild/pages/page_{n:02d}"
    with open(base + "/tiles.json") as f:
        meta = json.load(f)
    result = {"page": n, "width": meta["width"], "height": meta["height"], "tiles": []}
    for tile in meta["tiles"]:
        if tile["blank"]:
            continue
        detected, _ = ocr(base + "/tiles/" + tile["name"] + ".png")
        texts = []
        for box, text, confidence in detected or []:
            xs = [point[0] for point in box]
            ys = [point[1] for point in box]
            texts.append(
                {
                    "text": text,
                    "conf": float(confidence),
                    "local_bbox": [min(xs), min(ys), max(xs), max(ys)],
                }
            )
        result["tiles"].append(
            {
                "name": tile["name"],
                "px": tile["px"],
                "norm": tile["norm"],
                "texts": texts,
            }
        )
    with open(f"work/U-32/rebuild/.ocr/page_{n:02d}.json", "w") as f:
        json.dump(result, f)
    return n, sum(len(tile["texts"]) for tile in result["tiles"])


if __name__ == "__main__":
    os.makedirs("work/U-32/rebuild/.ocr", exist_ok=True)
    started = time.time()
    for n in range(1, 40):
        if os.path.exists(f"work/U-32/rebuild/.ocr/page_{n:02d}.json"):
            continue
        print(page_ocr(n), flush=True)
    print("elapsed", time.time() - started)
