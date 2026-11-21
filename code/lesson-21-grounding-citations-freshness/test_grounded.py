"""Checks that run anywhere: no Ollama, no model.

    python -m pytest test_grounded.py -q
"""
import math
import zlib
from collections import Counter

import pytest

from grounded import HelpCentre, check_citations
from pages import CHANGES_DIR, load_pages, sections
from questions import QUESTIONS, grade
from search import tokens


def toy_embed(texts):
    out = []
    for text in texts:
        b = [0.0] * 64
        for w, c in Counter(tokens(text)).items():
            b[zlib.crc32(w.encode()) % 64] += c
        n = math.sqrt(sum(x * x for x in b)) or 1.0
        out.append([x / n for x in b])
    return out


PAGES = load_pages()


def before_pages():
    old = {p.stem.replace("-before", ""): p.read_text() for p in CHANGES_DIR.glob("*-before.md")}
    return PAGES | old


def test_every_page_has_a_date_and_it_reaches_every_section():
    for s in sections(PAGES):
        assert len(s.updated) == 10
    assert {s.updated for s in sections(PAGES) if s.source == "faq"} == {"2025-03-10"}


def test_a_page_without_a_date_is_an_error():
    with pytest.raises(ValueError):
        sections({"x": "# X\n\n## A\n\ntext"})


def test_refresh_re_embeds_only_the_edited_sections():
    calls = []

    def counting(texts):
        calls.append(len(texts))
        return toy_embed(texts)

    hc = HelpCentre(embed=counting, pages=before_pages())
    first = len(hc.sections)
    report = hc.load(PAGES)
    assert report["embedded_ids"] == ["shipping-and-delivery#1", "warranty#0"]
    assert report["kept"] == first - 2 and report["removed"] == ["shipping-and-delivery#1", "warranty#0"]
    assert calls[0] == first and calls[1] == 2


def test_the_old_faq_still_states_the_old_numbers():
    faq = " ".join(s.text for s in sections(PAGES) if s.source == "faq")
    for old in ("12 months", "18 months", "6 months", "₹499", "₹49"):
        assert old in faq


def test_citation_check_needs_the_section_and_the_exact_words():
    hc = HelpCentre(embed=toy_embed)
    w = next(s for s in hc.sections if s.section_id == "warranty#0")
    ok = 'It is covered for 24 months.\nSources:\n[warranty#0] "is now covered for 24 months"'
    assert check_citations(ok, [w]) == {"cited": ["warranty#0"], "valid": 1, "invalid": 0}
    made_up = 'Sources:\n[warranty#0] "covered for two full years"'
    assert check_citations(made_up, [w])["invalid"] == 1
    not_read = 'Sources:\n[faq#0] "covered for a full year"'
    assert check_citations(not_read, [w])["invalid"] == 1


def test_grade_separates_right_stale_and_wrong():
    q = QUESTIONS[0]
    assert grade("Yes, it is now covered for 24 months.", q) == "RIGHT"
    assert grade("Yes, it is covered for a full year, 12 months.", q) == "STALE"
    assert grade("It has a warranty.", q) == "WRONG"
    assert grade("The FAQ says 12 months, but the warranty page says 24 months.", q) == "MIXED"
    assert grade("I don't know.\nSources:", QUESTIONS[-1]) == "RIGHT"


def test_a_trimmed_quote_still_counts_and_none_of_the_passages_is_dont_know():
    hc = HelpCentre(embed=toy_embed)
    w = next(s for s in hc.sections if s.section_id == "warranty#0")
    assert check_citations('Sources:\n[warranty#0] "The AX-220, the wireless model, is now covered for 24 months..."', [w])["valid"] == 1
    assert grade("None of the provided help-centre passages mention a student discount.", QUESTIONS[-1]) == "RIGHT"
