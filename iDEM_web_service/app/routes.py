from __future__ import annotations

import re
from functools import lru_cache
from typing import List, Tuple, Optional, Dict, Any

import requests
import spacy
from fastcoref import LingMessCoref, spacy_component
from flask import Blueprint, request, jsonify, g
from sqlalchemy.orm import Session

from .auth import require_api_key
from .config import get_config
from .database import SessionLocal, engine
from .models import User, TextJob, SentenceResult, SimplificationRule

bp = Blueprint("api", __name__)
config = get_config()


def get_db_session() -> Session:
    return SessionLocal()


SUPPORTED_LANGS = {
    "en": "en_core_web_sm",
    "it": "it_core_news_sm",
    "es": "es_core_news_sm",
    "ca": "ca_core_news_sm",
}

# Paragraph splitting: blank lines separate paragraphs
PARA_SPLIT_RE = re.compile(r"\n\s*\n+", flags=re.MULTILINE)


def split_into_paragraphs(text: str) -> list[str]:
    """
    Split text into paragraphs using blank lines as separators.
    Keeps only non-empty paragraphs (trimmed).
    """
    text = (text or "").strip()
    if not text:
        return []
    paras = [p.strip() for p in PARA_SPLIT_RE.split(text) if p.strip()]
    return paras


def join_simplified_sentences(simplified_sents: list[str]) -> str:
    """
    Join simplified sentences back into a paragraph.
    Default: join with spaces (safe for Latin scripts).
    """
    simplified_sents = [s.strip() for s in simplified_sents if (s or "").strip()]
    return " ".join(simplified_sents).strip()


@lru_cache(maxsize=8)
def get_spacy_nlp(lang_code: str):
    """
    Load and cache a spaCy model for the given language code.
    Raises ValueError if the language is not supported.
    """
    model_name = SUPPORTED_LANGS.get(lang_code)
    if not model_name:
        raise ValueError(f"Unsupported language code for sentence splitting: {lang_code}")
    return spacy.load(model_name)


@lru_cache(maxsize=1)
def get_coref_nlp():
    """
    English-only spaCy pipeline with fastcoref attached.
    """
    nlp = spacy.load("en_core_web_sm", exclude=["parser", "lemmatizer", "ner", "textcat"])
    if "fastcoref" not in nlp.pipe_names:
        nlp.add_pipe(
            "fastcoref",
            config={
                "model_architecture": "LingMessCoref",
                "model_path": "biu-nlp/lingmess-coref",
                "device": "cpu",  # switch to "cuda:0"
            },
        )
    return nlp


def resolve_anaphora(text: str, lang: str = "en") -> str:
    """
    Run coreference resolution and return the resolved text.
    Only applied for English; for other langs, returns the original text.
    """
    text = (text or "").strip()
    if not text:
        return text

    if lang != "en":
        return text

    nlp = get_coref_nlp()
    doc = nlp(
        text,
        component_cfg={"fastcoref": {"resolve_text": False}},
    )
    #resolved = getattr(doc._, "resolved_text", None)
    #resolved or text
    return text


@bp.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok"}), 200


def split_into_sentences(text: str, lang: str = "en") -> list[str]:
    """
    Split text into sentences using spaCy, with a safe fallback.
    `lang` should be one of SUPPORTED_LANGS keys ('en', 'es', etc.).
    """
    text = (text or "").strip()
    if not text:
        return []

    try:
        nlp = get_spacy_nlp(lang)
        doc = nlp(text)
        sentences = [sent.text.strip() for sent in doc.sents if sent.text.strip()]
        if sentences:
            return sentences
    except Exception:
        # log e here if you want
        pass

    # Fallback: basic splitter
    parts = [s.strip() for s in text.replace("!", ".").replace("?", ".").split(".")]
    return [p for p in parts if p]


# ---------- Helper functions to call remote services ----------


def call_classifier(text: str) -> dict:
    """
    Call the classifier microservice over HTTP.

    POST /predict
      { "text": "..." }

    Response:
      {
        "model_name": "...",
        "prediction": { "label": "Simple" | "Complex", ... }
      }
    """
    if not getattr(config, "USE_REMOTE_SERVICES", True):
        raise RuntimeError("Remote services disabled but classifier import is removed")

    url = getattr(config, "CLASSIFIER_URL", None)
    if not url:
        raise RuntimeError("CLASSIFIER_URL is not configured")

    resp = requests.post(
        f"{url}/predict",
        json={"text": text},
        timeout=30,
    )
    resp.raise_for_status()
    data = resp.json()

    prediction = data.get("prediction", {}) or {}
    label = prediction.get("label", "Unknown")
    model_name = data.get("model_name")

    return {
        "label": label,
        "model_version": model_name,
        "raw": data,
    }


def call_simplifier(
    text: str,
    classification: str | None = None,
    project: str | None = None,
    lang: str | None = None,
) -> dict:
    """
    Call the simplifier microservice over HTTP.

    POST /simp
      { "text": "...", "lang": "en" }

    Response:
      { "input": "...", "simplified": "...", "model": "...", "lang": "en" }
    """
    if not getattr(config, "USE_REMOTE_SERVICES", True):
        raise RuntimeError("Remote services disabled but simplifier import is removed")

    url = getattr(config, "SIMPLIFIER_URL", None)
    if not url:
        raise RuntimeError("SIMPLIFIER_URL is not configured")

    payload = {"text": text}
    if lang is not None:
        payload["lang"] = lang
    print(payload)
    resp = requests.post(
        f"{url}/simp",
        json=payload,
        timeout=300,
    )
    resp.raise_for_status()
    data = resp.json()

    simplified = data.get("simplified", text)
    model = data.get("model")

    return {
        "simplified_text": simplified,
        "model_version": model,
        "raw": data,
    }


def call_translator(
    text: str,
    source_lang: str,
    target_lang: str,
    project: str | None = None,
) -> dict:
    """
    Call the translator microservice over HTTP.
    Expects POST /translate:
      { "text": "...", "source_lang": "...", "target_lang": "...", "project": "idem" }

    Response:
      { "translated_text": "...", "model_version": "..." }
    """
    if not getattr(config, "USE_REMOTE_SERVICES", True):
        raise RuntimeError("Remote services disabled but translator import is removed")

    url = getattr(config, "TRANSLATION_URL", None)
    if not url:
        raise RuntimeError("TRANSLATION_URL is not configured")

    payload = {
        "text": text,
        "source_lang": source_lang,
        "target_lang": target_lang,
    }
    if project:
        payload["project"] = project

    resp = requests.post(
        f"{url}/translate",
        json=payload,
        timeout=60,
    )
    resp.raise_for_status()
    return resp.json()


def apply_rules_locally(text: str, rules: list[tuple[str, str]]) -> str:
    """
    Apply simple phrase replacements from DB.
    """
    result = text
    for phrase, replacement in rules:
        if phrase:
            result = result.replace(phrase, replacement)
    return result


@bp.route("/debug_db", methods=["GET"])
def debug_db():
    return jsonify({"db_url": str(engine.url)})


# ---------- Main route ----------


@bp.route("/process_sentences", methods=["POST"])
@require_api_key
def process_sentences():
    data = request.get_json() or {}
    text = data.get("text")
    target_lang = data.get("target_lang")  
    lang = data.get("lang") or "en"
    print("Passed Language:", data.get("lang"))
    if not text:
        return jsonify({"error": "Missing 'text'"}), 400
    print("lang", lang)

    user: User = g.current_user
    project = user.project

    db = get_db_session()
    try:
        # 1) create job
        # job = TextJob(user_id=user.id, original_text=text)
        # db.add(job)
        # db.commit()
        # db.refresh(job)

        # 2) split original text into paragraphs FIRST (so we can reconstruct)
        paragraphs = split_into_paragraphs(text)

        # 3) rules
        # rules_qs = (
        #     db.query(SimplificationRule)
        #     .filter_by(project=project, active=True)
        #     .all()
        # )
        # rules = [(r.phrase, r.replacement) for r in rules_qs]
        rules = []

        results_payload: list[dict] = []
        simplified_paragraphs_payload: list[dict] = []
        resolved_paragraphs: list[str] = []

        global_sent_idx = 0

        for p_idx, para in enumerate(paragraphs):
            # Coref per paragraph (English-only) to preserve paragraph boundaries
            #resolved_para = resolve_anaphora(para, lang=lang)
            resolved_para = para
            resolved_paragraphs.append(resolved_para)

            # Sentence split per paragraph
            #para_sents = split_into_sentences(resolved_para, lang=lang)
            para_sents = split_into_sentences(para, lang=lang)

            para_simplified_sents: list[str] = []

            for sent in para_sents:


                # cls_resp = call_classifier(sent)
                # label = cls_resp.get("label", "Unknown")
                label = "Unknown"
                # cls_model_version = cls_resp.get("model_version")
                is_complex = label.lower() == "complex"
                cls_model_version = ""

                #### This should be removed when the classifier is fixed!!!
                is_complex = True

                print("langA", lang)
                if is_complex:
                    preprocessed = apply_rules_locally(sent, rules) if rules else sent
                    print("langB", lang)
                    simp_resp = call_simplifier(
                        text=preprocessed,
                        classification=label,
                        project=project,
                        lang=lang,
                    )
                    simplified = simp_resp.get("simplified_text", preprocessed)
                    simp_model_version = simp_resp.get("model_version")
                else:
                    simplified = sent
                    simp_model_version = None

                translated = None
                trans_model_version = None

                # Store sentence-level row (sentence_index is global across the text)
                row = SentenceResult(
                    job_id=0,
                    sentence_index=global_sent_idx,
                    original_sentence=sent,
                    is_complex=is_complex,
                    classification_label=label,
                    simplified_sentence=simplified,
                    translated_sentence=translated,
                    classified_model_version=cls_model_version,
                    simplified_model_version=simp_model_version,
                    translated_model_version=trans_model_version,
                )
                db.add(row)

                results_payload.append(
                    {
                        "index": global_sent_idx,
                        "paragraph_index": p_idx,  # NEW: helps clients rebuild paragraphs too
                        "original": sent,
                        "is_complex": is_complex,
                        "classification": label,
                        "simplified": simplified,
                        "translated": translated,
                        "lang": lang,
                    }
                )

                para_simplified_sents.append(simplified)
                global_sent_idx += 1

            # Reconstruct simplified paragraph from simplified sentences
            simplified_para = join_simplified_sentences(para_simplified_sents)

            simplified_paragraphs_payload.append(
                {
                    "paragraph_index": p_idx,
                    "original_paragraph": para,
                    "resolved_paragraph": resolved_para,
                    "simplified_paragraph": simplified_para,
                    "sentence_count": len(para_sents),
                    "lang": lang,
                }
            )

        db.commit()

        # Full reconstructed texts (preserving paragraph breaks)
        resolved_text = "\n\n".join(resolved_paragraphs)
        simplified_text = "\n\n".join(
            p["simplified_paragraph"] for p in simplified_paragraphs_payload
        )

        return jsonify(
            {
                # "job_id": job.id,
                "resolved_text": resolved_text,
                "sentences": results_payload,
                "simplified_paragraphs": simplified_paragraphs_payload,
                "simplified_text": simplified_text,
            }
        ), 201

    except Exception as e:
        db.rollback()
        return jsonify({"error": str(e)}), 500

    finally:
        db.close()

