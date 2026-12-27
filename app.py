# -*- coding: utf-8 -*-

"""
Smart Sentiment API
Flask server for C# Windows Forms & Web UI.
"""

import json
import os
import re
import urllib.parse
import urllib.request
from pathlib import Path

import joblib
import numpy as np

from flask import Flask, jsonify, request
from flask_cors import CORS

from text_cleaner import clean_text_enhanced


# =====================================
# Flask configuration
# =====================================

app = Flask(__name__)
app.json.ensure_ascii = False

CORS(app)


@app.after_request
def fix_json_encoding(response):
    if response.is_json:
        response.headers["Content-Type"] = (
            "application/json; charset=utf-8"
        )
    return response


# =====================================
# Sentiment labels
# =====================================

ARABIC_LABELS = {
    "positive": "إيجابي",
    "negative": "سلبي",
    "neutral": "محايد"
}

NUMERIC_LABELS = {
    "negative": 0,
    "neutral": 1,
    "positive": 2
}


# =====================================
# Load trained model
# =====================================

MODEL_PATH = (
    Path(__file__).resolve().parent
    / "results_python"
    / "sentiment_pipeline.joblib"
)

if not MODEL_PATH.exists():
    raise FileNotFoundError(
        "Model file not found: " + str(MODEL_PATH)
    )

MODEL_BUNDLE = joblib.load(MODEL_PATH)

PIPELINE = MODEL_BUNDLE["pipeline"]
CLASSES = list(MODEL_BUNDLE["classes"])


# =====================================
# Sentiment prediction
# =====================================

def predict_one(raw_text):
    cleaned = clean_text_enhanced(raw_text)

    predicted_label = str(
        PIPELINE.predict([cleaned])[0]
    ).lower()

    if hasattr(PIPELINE, "predict_proba"):
        probs = PIPELINE.predict_proba([cleaned])[0]
    else:
        scores = PIPELINE.decision_function([cleaned])
        scores = np.asarray(scores).reshape(-1)
        if len(scores) == 1 and len(CLASSES) == 2:
            scores = np.array([-scores[0], scores[0]])
        scores = scores - np.max(scores)
        exp_scores = np.exp(scores)
        probs = exp_scores / np.sum(exp_scores)

    prob_map = {
        str(cls).lower(): round(float(prob), 4)
        for cls, prob in zip(CLASSES, probs)
    }

    confidence = round(
        float(prob_map.get(
            predicted_label,
            max(probs)
        )),
        4
    )

    return {
        "text": raw_text,
        "cleaned_text": cleaned,
        "sentiment": predicted_label,
        "sentiment_ar": ARABIC_LABELS.get(
            predicted_label, ""
        ),
        "label": NUMERIC_LABELS.get(
            predicted_label, -1
        ),
        "confidence": confidence,
        "probabilities": {
            "negative": prob_map.get("negative", 0.0),
            "neutral": prob_map.get("neutral", 0.0),
            "positive": prob_map.get("positive", 0.0)
        }
    }


# =====================================
# Offline Arabic Lexicon Fallback
# =====================================

ARABIC_LEXICON_MAP = {
    "انا سعيدة": "I am happy",
    "أنا سعيدة": "I am happy",
    "انا سعيد": "I am happy",
    "أنا سعيد": "I am happy",
    "سعيد": "happy",
    "سعيدة": "happy",
    "فرحان": "happy",
    "فرحانة": "happy",
    "مبسوط": "happy",
    "مبسوطة": "happy",
    "ممتاز": "excellent",
    "ممتاز جدا": "very excellent",
    "ممتازة": "excellent",
    "جيد": "good",
    "جيد جدا": "very good",
    "جيدة": "good",
    "رائع": "great",
    "رائعة": "great",
    "جميل": "nice",
    "جميلة": "nice",
    "رهيب": "awesome",
    "احب": "love",
    "أحب": "love",
    "انصح به": "recommended",
    "أنصح به": "recommended",
    "انا حزين": "I am sad",
    "أنا حزين": "I am sad",
    "انا حزينة": "I am sad",
    "أنا حزينة": "I am sad",
    "حزين": "sad",
    "حزينة": "sad",
    "سيء": "bad",
    "سيئ": "bad",
    "سيئة": "bad",
    "سيء جدا": "very bad",
    "سيئ جدا": "very bad",
    "فظيع": "terrible",
    "مقرف": "disgusting",
    "محبط": "disappointing",
    "اكره": "hate",
    "أكره": "hate",
    "لا انصح به": "not recommended",
    "لا أنصح به": "not recommended",
    "عادي": "okay",
    "متوسط": "average",
    "المنتج بحاجة للتحسين": "needs improvement"
""المنتج بحاجة للتحسين": "needs improvement",
    "المنتج بحاجه للتحسين": "needs improvement",
    "بحاجة للتحسين": "needs improvement",
    "بحاجه للتحسين": "needs improvement",
    "يحتاج تحسين": "needs improvement",
    "يحتاج الى تحسين": "needs improvement",
    "يحتاج إلى تحسين": "needs improvement",
}


def _normalize_arabic_for_lexicon(text):
    normalized = re.sub(r"[إأآا]", "ا", text)
    normalized = re.sub(r"ى", "ي", normalized)
    normalized = re.sub(r"ة", "ه", normalized)
    return re.sub(r"\s+", " ", normalized).strip()


def _offline_arabic_translate(text):
    raw_norm = re.sub(r"\s+", " ", text.strip())
    if raw_norm in ARABIC_LEXICON_MAP:
        return ARABIC_LEXICON_MAP[raw_norm]

    folded_norm = _normalize_arabic_for_lexicon(raw_norm)
    folded_map = {
        _normalize_arabic_for_lexicon(k): v
        for k, v in ARABIC_LEXICON_MAP.items()
    }
    if folded_norm in folded_map:
        return folded_map[folded_norm]

    tokens = re.findall(r"[\u0600-\u06FF]+|[^\s\u0600-\u06FF]+", raw_norm)
    mapped = [
        ARABIC_LEXICON_MAP.get(
            tok,
            folded_map.get(_normalize_arabic_for_lexicon(tok), tok),
        )
        for tok in tokens
    ]
    translated = " ".join(mapped).strip()
    return translated if translated != raw_norm else ""

# =====================================
# Translation function
# =====================================

def translate_text(text, source_lang, target_lang):
    if source_lang == target_lang:
        return text, "identity"

    custom_url = (os.environ.get("TRANSLATE_API_URL") or "").strip()
    if custom_url:
        try:
            payload_req = json.dumps({
                "q": text,
                "source": source_lang,
                "target": target_lang,
                "format": "text",
            }).encode("utf-8")
            req = urllib.request.Request(
                custom_url,
                data=payload_req,
                headers={
                    "Content-Type": "application/json",
                    "User-Agent": "Mozilla/5.0",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=5) as response:
                payload = json.loads(response.read().decode("utf-8"))
            translated = (payload.get("translatedText") or "").strip()
            if translated:
                return translated, "custom_api"
        except Exception as exc:
            app.logger.warning("custom_api failed: %s", exc)

    try:
        query = urllib.parse.urlencode({
            "client": "gtx",
            "sl": source_lang,
            "tl": target_lang,
            "dt": "t",
            "q": text,
        })
        url = "https://translate.googleapis.com/translate_a/single?" + query
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=4) as response:
            payload = json.loads(response.read().decode("utf-8"))
        translated = "".join(
            part[0] for part in payload[0] if part and part[0]
        ).strip()
        if translated:
            return translated, "google_gtx"
    except Exception as exc:
        app.logger.warning("google_gtx failed: %s", exc)

    try:
        query = urllib.parse.urlencode({
            "q": text,
            "langpair": f"{source_lang}|{target_lang}",
        })
        url = "https://api.mymemory.translated.net/get?" + query
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=5) as response:
            payload = json.loads(response.read().decode("utf-8"))
        translated = (
            (payload.get("responseData") or {}).get("translatedText") or ""
        ).strip()
        if translated and translated.lower() != text.lower():
            return translated, "mymemory"
    except Exception as exc:
        app.logger.warning("mymemory failed: %s", exc)

    if source_lang == "ar" and target_lang == "en":
        lex_translated = _offline_arabic_translate(text)
        if lex_translated:
            return lex_translated, "lexicon_fallback"

    return text, "offline_fallback"


# =====================================
# Health check
# =====================================

@app.route("/", methods=["GET"])
@app.route("/health", methods=["GET"])
def health_check():
    return jsonify({
        "status": "ok",
        "service": "Sentiment Analysis API",
        "model_name": MODEL_BUNDLE.get("model_name", ""),
        "test_accuracy": float(MODEL_BUNDLE.get("test_accuracy", 0.0)),
        "test_macro_f1": float(MODEL_BUNDLE.get("test_macro_f1", 0.0))
    })


# =====================================
# Predict endpoint
# =====================================

def _looks_arabic(text):
    return any("\u0600" <= ch <= "\u06FF" for ch in text)


@app.route("/predict", methods=["POST"])
def predict_endpoint():
    data = request.get_json(silent=True) or {}
    text = data.get("text", "")

    if not isinstance(text, str) or not text.strip():
        return jsonify({
            "error": "Please enter a valid text."
        }), 400

    raw = text.strip()
    translated_text = raw
    engine = "identity"
    used_translation = False

    if _looks_arabic(raw):
        translated_text, engine = translate_text(raw, "ar", "en")
        used_translation = True

    result = predict_one(translated_text if used_translation else raw)
    result["original_text"] = raw
    result["translated_text"] = translated_text
    result["translation_engine"] = engine
    return jsonify(result)


# =====================================
# Batch prediction
# =====================================

@app.route("/predict_batch", methods=["POST"])
def predict_batch_endpoint():
    data = request.get_json(silent=True) or {}
    texts = data.get("texts", [])

    if not isinstance(texts, list) or len(texts) == 0:
        return jsonify({
            "error": "Please provide a non-empty texts list."
        }), 400

    results = [predict_one(str(t)) for t in texts]

    return jsonify({
        "count": len(results),
        "results": results
    })


# =====================================
# Translate and analyze endpoint
# =====================================

@app.route("/translate_sentiment", methods=["POST"])
def translate_sentiment_endpoint():
    data = request.get_json(silent=True) or {}

    text = (data.get("text") or "").strip()
    source_lang = (data.get("source_lang") or "ar").strip().lower()
    target_lang = (data.get("target_lang") or "en").strip().lower()

    if not text:
        return jsonify({
            "error": "Please enter a valid text."
        }), 400

    if source_lang not in ("ar", "en") or target_lang not in ("ar", "en"):
        return jsonify({
            "error": "Supported languages are ar and en."
        }), 400

    before = predict_one(text)
    translated_text, engine = translate_text(text, source_lang, target_lang)
    after = predict_one(translated_text)

    adjusted = False
    if (
        before["sentiment"] != after["sentiment"]
        and before["sentiment"] in ("positive", "negative")
    ):
        if target_lang == "en":
            cue = "Great! " if before["sentiment"] == "positive" else "Unfortunately, "
        else:
            cue = "رائع، " if before["sentiment"] == "positive" else "للأسف، "

        candidate = cue + translated_text
        candidate_pred = predict_one(candidate)
        if candidate_pred["sentiment"] == before["sentiment"]:
            translated_text = candidate
            after = candidate_pred
            adjusted = True

    return jsonify({
        "original_text": text,
        "source_lang": source_lang,
        "target_lang": target_lang,
        "translated_text": translated_text,
        "engine": engine,
        "sentiment_adjusted": adjusted,
        "before": before,
        "after": after,
        "sentiment_preserved": (before["sentiment"] == after["sentiment"])
    })


# =====================================
# Run server
# =====================================

if __name__ == "__main__":
    print("====================================")
    print(" Smart Sentiment API")
    print(" Server is running...")
    print(" http://127.0.0.1:5000")
    print("====================================")

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=False
    )
