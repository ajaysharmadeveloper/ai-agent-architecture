"""A vector index that knows what changed.

The index keeps one vector per section, keyed by the section's fingerprint (a hash of its words).
refresh() compares the pages on disk with what is indexed:
    kept      same words as last time, the old vector is reused, no model call
    embedded  new or edited sections, embedded now
    removed   sections that no longer exist, dropped so they can't be found any more

Reindex on change, not on a timer, and only what changed.
"""
import time

import local_llm
from pages import Section


class IndexStore:
    def __init__(self, embed=local_llm.embed):
        self.embed = embed
        self.sections: list[Section] = []
        self.vectors: list[list[float]] = []
        self.cache: dict[str, list[float]] = {}

    def refresh(self, sections: list[Section]) -> dict:
        started = time.time()
        new = [s for s in sections if s.fingerprint not in self.cache]
        if new:
            for s, v in zip(new, self.embed([s.text for s in new])):
                self.cache[s.fingerprint] = v
        live = {s.fingerprint for s in sections}
        removed = [s.section_id for s in self.sections if s.fingerprint not in live]
        self.cache = {f: v for f, v in self.cache.items() if f in live}
        self.sections = sections
        self.vectors = [self.cache[s.fingerprint] for s in sections]
        return {"sections": len(sections), "kept": len(sections) - len(new), "embedded": len(new),
                "embedded_ids": [s.section_id for s in new], "removed": removed,
                "seconds": round(time.time() - started, 2)}

    def search(self, query: str, k: int) -> list[int]:
        q = self.embed([query])[0]
        scores = [sum(a * b for a, b in zip(q, v)) for v in self.vectors]
        return sorted(range(len(scores)), key=lambda i: -scores[i])[:k]
