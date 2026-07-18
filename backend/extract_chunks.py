"""
Extracts text from the bank circular PDFs and chunks by numbered section
(e.g. "1. Summary", "2. Interaction With..."). Each chunk = one complete
section, tagged with doc metadata so the Report Agent can cite it properly.
"""
import re
import json
import pdfplumber
from pathlib import Path

PDF_DIR = Path(__file__).parent.parent / "data" / "bank_circulars"
OUT_FILE = Path(__file__).parent.parent / "data" / "rag_chunks.json"

# Metadata we know because we authored these documents ourselves
DOC_METADATA = {
    "settlement_sla_policy.pdf": {"doc_id": "SOP-SETL-014", "title": "Settlement SLA Policy"},
    "bank_c_batch_retry_advisory.pdf": {"doc_id": "ADV-BANKC-007", "title": "Acquiring Bank Advisory: Bank_C Batch Reconciliation - Known Limitation"},
    "chargeback_and_provisional_credit_guidelines.pdf": {"doc_id": "SOP-RISK-022", "title": "Chargeback Risk and Provisional Credit Guidelines"},
}

SECTION_PATTERN = re.compile(r"^\d+\.\s+.+$", re.MULTILINE)


def extract_text(pdf_path: Path) -> str:
    text_parts = []
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            t = page.extract_text()
            if t:
                text_parts.append(t)
    return "\n".join(text_parts)


def chunk_by_section(full_text: str, doc_id: str, title: str, filename: str):
    # Strip the header band / doc-id line noise before splitting on numbered sections
    matches = list(SECTION_PATTERN.finditer(full_text))
    chunks = []
    for i, m in enumerate(matches):
        start = m.start()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(full_text)
        section_text = full_text[start:end].strip()
        heading_line = section_text.split("\n")[0]
        chunks.append({
            "chunk_id": f"{doc_id}-S{i+1}",
            "doc_id": doc_id,
            "doc_title": title,
            "source_file": filename,
            "section_heading": heading_line,
            "text": section_text,
        })
    return chunks


def main():
    all_chunks = []
    for filename, meta in DOC_METADATA.items():
        pdf_path = PDF_DIR / filename
        full_text = extract_text(pdf_path)
        chunks = chunk_by_section(full_text, meta["doc_id"], meta["title"], filename)
        all_chunks.extend(chunks)
        print(f"{filename}: extracted {len(chunks)} section chunks")

    with open(OUT_FILE, "w") as f:
        json.dump(all_chunks, f, indent=2)

    print(f"\nTotal chunks: {len(all_chunks)}")
    print(f"Written to: {OUT_FILE}")
    return all_chunks


if __name__ == "__main__":
    main()
