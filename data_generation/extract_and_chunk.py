"""
Phase 3, Step 1: Extract + chunk the bank circular PDFs.
No network needed - this runs fully offline, PDFs only.
"""
import re
import json
from pathlib import Path
from pypdf import PdfReader
from langchain_text_splitters import RecursiveCharacterTextSplitter

DATA = Path(__file__).parent.parent / "data"
CIRCULARS = DATA / "bank_circulars"
OUT = DATA / "rag_chunks.json"

# Matches our known header/footer pattern so we can strip it from extracted text
HEADER_PATTERN = re.compile(r"SETTLEMENT OPERATIONS.*?\n")
FOOTER_PATTERN = re.compile(r"(Internal|Confidential)[^\n]*Internal Use Only[^\n]*Page \d+\n?")
DOC_ID_PATTERN = re.compile(r"\b([A-Z]{2,4}-[A-Z0-9]+-\d{3})\b")  # e.g. ADV-BANKC-007, SOP-SETL-014


def clean_text(raw_text: str) -> str:
    text = HEADER_PATTERN.sub("", raw_text)
    text = FOOTER_PATTERN.sub("", text)
    return re.sub(r"\n{2,}", "\n", text).strip()


def extract_and_chunk():
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=400,
        chunk_overlap=60,
        separators=["\n\n", "\n", ". ", " "],
    )

    all_chunks = []
    for pdf_path in sorted(CIRCULARS.glob("*.pdf")):
        reader = PdfReader(str(pdf_path))
        raw_text = "\n".join(page.extract_text() for page in reader.pages)
        cleaned = clean_text(raw_text)

        doc_id_match = DOC_ID_PATTERN.search(cleaned)
        doc_id = doc_id_match.group(1) if doc_id_match else pdf_path.stem

        title_line = cleaned.split("\n")[0].strip()

        chunks = splitter.split_text(cleaned)
        for i, chunk in enumerate(chunks):
            all_chunks.append({
                "chunk_id": f"{doc_id}-chunk{i}",
                "doc_id": doc_id,
                "source_file": pdf_path.name,
                "title": title_line,
                "text": chunk,
            })
        print(f"{pdf_path.name} -> doc_id={doc_id}, {len(chunks)} chunks")

    with open(OUT, "w") as f:
        json.dump(all_chunks, f, indent=2)
    print(f"\nTotal chunks: {len(all_chunks)} -> written to {OUT}")
    return all_chunks


if __name__ == "__main__":
    extract_and_chunk()
