"""Evidence-based checks, not OCR accuracy estimates or cross-engine scores."""
import unicodedata

from app.core.config import get_settings


def page_texts(normalized: dict) -> dict[int, str]:
    result = {}
    for page in normalized["pages"]:
        texts = [block.get("text") or "" for block in sorted(
            (b for b in normalized["blocks"] if b["page_number"] == page["page_number"]),
            key=lambda b: b["reading_order"])]
        text = " ".join(texts).strip() or page.get("raw_text") or ""
        result[page["page_number"]] = " ".join(unicodedata.normalize("NFC", text).split())
    return result


def evaluate_quality(normalized: dict, profile: dict, previous: dict | None = None) -> dict:
    settings = get_settings()
    texts = page_texts(normalized)
    issues, reviews = [], []
    expected_count = profile.get("page_count")
    if profile.get("file_type") in {"jpg", "jpeg", "png", "webp"}:
        expected_count = 1
    if expected_count is not None and set(texts) != set(range(1, expected_count + 1)):
        issues.append({"code": "page_set_mismatch", "severity": "reject"})
    for page in profile.get("pages", []):
        if page.get("has_useful_text") is True and not texts.get(page["page_number"], ""):
            issues.append({"code": "source_text_missing", "severity": "reject", "page_number": page["page_number"]})
    if profile.get("text_char_count", 0) and not any(texts.values()):
        issues.append({"code": "source_text_missing", "severity": "reject"})
    # An empty image/scan may be blank; absence of OCR text alone is not proof of failure.
    known_blank = {p["page_number"] for p in profile.get("pages", [])
                   if p.get("text_char_count") == 0 and p.get("image_count") == 0}
    for page, text in texts.items():
        if not text and page not in known_blank:
            issues.append({"code": "no_text_detected", "severity": "review", "page_number": page})
    compared = page_texts(previous) if previous is not None else {}
    disagreement = {page for page, text in texts.items() if text and compared.get(page) and text != compared[page]}
    for page in sorted(disagreement):
        issues.append({"code": "engine_text_disagreement", "severity": "review", "page_number": page})
    measured, low = 0, 0
    for block in normalized["blocks"]:
        reasons = []
        if block.get("bbox") is None:
            reasons.append("geometry_missing")
        if block["block_type"] == "unknown":
            reasons.append("unknown_block_type")
        confidence = block.get("confidence")
        # Only Paddle's recognition confidence has a configured threshold in v1.
        if normalized["source"] == "paddleocr" and (block.get("text") or "").strip() and confidence is not None:
            measured += 1
            if confidence < settings.ocr_paddle_min_confidence:
                low += 1
                reasons.append("low_recognition_confidence")
        if block["page_number"] in disagreement and (block.get("text") or "").strip():
            reasons.append("engine_text_disagreement")
        if block.get("needs_review") and not reasons:
            reasons.append("engine_requested_review")
        if reasons:
            reviews.append({"page_number": block["page_number"], "reading_order": block["reading_order"], "reasons": reasons})
    if measured and low / measured >= settings.ocr_paddle_max_low_confidence_ratio:
        issues.append({"code": "too_many_low_confidence_blocks", "severity": "reject"})
    decision = "reject" if any(issue["severity"] == "reject" for issue in issues) else "review" if issues or reviews else "accept"
    report = {"version": "quality-v1", "decision": decision, "issues": issues, "block_reviews": reviews,
              "thresholds": {"paddle_min_confidence": settings.ocr_paddle_min_confidence,
                             "paddle_max_low_confidence_ratio": settings.ocr_paddle_max_low_confidence_ratio},
              "counts": {"confidence_blocks": measured, "low_confidence_blocks": low}}
    apply_quality_report(normalized, report)
    return report


def apply_quality_report(normalized: dict, report: dict | None) -> None:
    if not report or report.get("version") != "quality-v1":
        return
    reviews = {(entry["page_number"], entry["reading_order"]): entry["reasons"] for entry in report["block_reviews"]}
    for block in normalized["blocks"]:
        reasons = reviews.get((block["page_number"], block["reading_order"]))
        if reasons:
            block["needs_review"] = True
            block["raw_json"] = {**(block.get("raw_json") or {}), "_scanofy_quality": {"review_reasons": reasons}}
