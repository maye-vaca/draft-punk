"""Bounded selectable-text excerpts, never inferred measurements or confirmed facts."""

import math


MAX_CHARACTERS = 100_000
MAX_RECTANGLES = 4_000
MAX_EXCERPT_CHARACTERS = 200_000


def extract(page, page_info):
    """Translate PDFium text boxes into the displayed CropBox paper frame."""
    text_page = page.get_textpage()
    try:
        characters = text_page.count_chars()
        if characters > MAX_CHARACTERS:
            return {"status": "manual-only-limit", "items": [], "omitted_boxes": 0,
                    "message": "Text character limit exceeded; use manual evidence transcription."}
        count = text_page.count_rects()
        if count > MAX_RECTANGLES:
            return {"status": "manual-only-limit", "items": [], "omitted_boxes": 0,
                    "message": "Text rectangle limit exceeded; use manual evidence transcription."}
        x, y, _, _ = page_info["crop_box_pt"]
        width, height = page_info["width_pt"], page_info["height_pt"]
        items, seen, omitted, total = [], set(), 0, 0
        for index in range(count):
            box = list(text_page.get_rect(index))
            relative = [box[0] - x, box[1] - y, box[2] - x, box[3] - y]
            if not (all(math.isfinite(value) for value in relative) and
                    0 <= relative[0] < relative[2] <= width and
                    0 <= relative[1] < relative[3] <= height):
                omitted += 1
                continue
            excerpt = text_page.get_text_bounded(*box, errors="strict")
            if not excerpt.strip():
                continue
            key = (*relative, excerpt)
            if key in seen:
                continue
            seen.add(key)
            total += len(excerpt)
            if total > MAX_EXCERPT_CHARACTERS:
                return {"status": "manual-only-limit", "items": [], "omitted_boxes": 0,
                        "message": "Excerpt size limit exceeded; use manual evidence transcription."}
            items.append({"anchor": {"page": page_info["page"], "rect_pt": relative,
                                     "frame": "crop-lower-left-pt"}, "excerpt": excerpt})
        return {"status": "available" if items else "no-selectable-text", "items": items,
                "omitted_boxes": omitted,
                "message": "Unverified PDF text layer; may omit, duplicate or reorder visible text. "
                           "Compare every excerpt with the drawing. No OCR or dimension inference."}
    finally:
        text_page.close()
