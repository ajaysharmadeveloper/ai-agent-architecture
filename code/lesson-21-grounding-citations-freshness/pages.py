"""Load the help centre WITH each page's date, and cut it into sections.

Every page starts with a line like  <!-- updated: 2026-11-01 -->  . That date travels with each of the
page's sections, so the search result can say how old it is. Lesson 18's chunker threw it away.
"""
import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

DOCS_DIR = Path(__file__).parent / "help_center"
CHANGES_DIR = Path(__file__).parent / "changes"
DATE = re.compile(r"<!--\s*updated:\s*(\d{4}-\d{2}-\d{2})\s*-->")


@dataclass
class Section:
    section_id: str    # "warranty#0"
    source: str        # "warranty"
    updated: str       # "2026-11-01", from the page
    text: str          # "Warranty > Headphones\n..."

    @property
    def fingerprint(self) -> str:
        """Changes when the words change. The reindexer re-embeds only sections whose fingerprint is new."""
        return hashlib.sha256(self.text.encode()).hexdigest()[:16]


def load_pages(docs_dir: Path = DOCS_DIR) -> dict[str, str]:
    return {p.stem: p.read_text() for p in sorted(docs_dir.glob("*.md"))}


def sections(pages: dict[str, str]) -> list[Section]:
    out = []
    for source, page in pages.items():
        date = DATE.search(page)
        if not date:
            raise ValueError(f"{source}.md has no <!-- updated: YYYY-MM-DD --> line")
        title, heading, body, n = source, None, [], 0
        for line in page.splitlines() + ["## "]:
            if line.startswith("# "):
                title = line[2:].strip()
            elif line.startswith("## "):
                if heading and body:
                    out.append(Section(f"{source}#{n}", source, date.group(1), f"{title} > {heading}\n" + " ".join(body)))
                    n += 1
                heading, body = line[3:].strip(), []
            elif line.strip() and not DATE.match(line.strip()):
                body.append(line.strip())
    return out
