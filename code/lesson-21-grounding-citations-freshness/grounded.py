"""Four ways to answer from a help centre that changed last week.

    plain       lesson 18's pipeline: one hybrid search, top 3, answer. No sources, no dates.
    cited       same search, but the answer must cite the section it used and copy the exact words it relied on.
                We then CHECK every citation: was that section really retrieved, and are those words really in it?
    dated       cited, and every passage shows the date its page was last updated. When two passages
                disagree, the model is told to trust the newer one.
    max_age     dated, and sections from pages nobody has touched in over a year are left out of the search.

Try it:
    python grounded.py "Is the AX-220 covered for a year?"
"""
import re
import sys
import time
from datetime import date

import local_llm
from index_store import IndexStore
from pages import Section, load_pages, sections
from search import KeywordIndex, fuse

TOP_K = 3
CANDIDATES = 10
TODAY = date(2026, 11, 17)   # fixed, so the run is repeatable
MAX_AGE_DAYS = 365

PLAIN_SYSTEM = (
    "You are the support assistant for an online shop. Answer the customer's question using only the "
    "help-centre passages you are given. If the passages don't contain the answer, say you don't know. "
    "Answer in one or two sentences."
)
CITE_RULES = (
    " After the answer, write a line that says Sources:, then one line per passage you used, in this form: "
    '[section id] "the exact words from that passage that support your answer". Copy the words exactly.'
)
DATE_RULES = (
    " Each passage shows when its page was last updated. Pages change, so passages can disagree. When they "
    "do, use the most recently updated one."
)

SOURCE_LINE = re.compile(r'\[([a-z0-9-]+#\d+)\]\s*"([^"]+)"')


class HelpCentre:
    def __init__(self, embed=local_llm.embed, pages: dict[str, str] | None = None):
        self.index = IndexStore(embed)
        self.load(pages if pages is not None else load_pages())

    def load(self, pages: dict[str, str]) -> dict:
        """(Re)index. Only new or edited sections are embedded again."""
        report = self.index.refresh(sections(pages))
        self.keywords = KeywordIndex(self.index.sections)
        return report

    @property
    def sections(self) -> list[Section]:
        return self.index.sections

    def search(self, query: str, k: int = TOP_K, max_age_days: int | None = None) -> list[int]:
        ranked = fuse([self.index.search(query, CANDIDATES), self.keywords.search(query, CANDIDATES)], CANDIDATES)
        if max_age_days is not None:
            ranked = [i for i in ranked if (TODAY - date.fromisoformat(self.sections[i].updated)).days <= max_age_days]
        return ranked[:k]

    def passages(self, found: list[int], dated: bool) -> str:
        out = []
        for i in found:
            s = self.sections[i]
            head = f"[{s.section_id}]" + (f" (page updated {s.updated})" if dated else "")
            out.append(f"{head}\n{s.text}")
        return "\n\n".join(out)


def check_citations(answer: str, found: list[Section]) -> dict:
    """A citation is valid when its section was retrieved AND its quoted words appear in that section."""
    by_id = {s.section_id: s for s in found}
    cited = SOURCE_LINE.findall(answer)
    # A quote may be trimmed with "..." at either end; the words between must still appear exactly.
    flat = lambda t: " ".join(t.lower().strip().strip(".…").strip().split())
    valid = [(sid, quote) for sid, quote in cited if sid in by_id and flat(quote) in flat(by_id[sid].text)]
    return {"cited": [sid for sid, _ in cited], "valid": len(valid), "invalid": len(cited) - len(valid)}


def answer(hc: HelpCentre, question: str, mode: str, chat=local_llm.chat) -> dict:
    started = time.time()
    found = hc.search(question, max_age_days=MAX_AGE_DAYS if mode == "max_age" else None)
    dated = mode in ("dated", "max_age")
    system = PLAIN_SYSTEM + ("" if mode == "plain" else CITE_RULES) + (DATE_RULES if dated else "")
    reply = chat(system, f"Help-centre passages:\n\n{hc.passages(found, dated)}\n\nCustomer question: {question}")
    used = [hc.sections[i] for i in found]
    return {"answer": reply["text"], "read": [f"{s.section_id} ({s.updated})" for s in used],
            "citations": check_citations(reply["text"], used), "prompt_tokens": reply["prompt_tokens"],
            "seconds": round(time.time() - started, 2)}


MODES = ("plain", "cited", "dated", "max_age")

if __name__ == "__main__":
    question = " ".join(sys.argv[1:]) or "Is the AX-220 covered for a year?"
    hc = HelpCentre()
    print(f"indexed {len(hc.sections)} sections\nquestion: {question}\n")
    for mode in MODES:
        r = answer(hc, question, mode)
        print(f"── {mode}\n   read: {', '.join(r['read'])}\n   citations: {r['citations']}\n   answer: {r['answer']}\n")
