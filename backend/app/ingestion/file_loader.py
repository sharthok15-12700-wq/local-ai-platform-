'''

# backend/app/ingestion/file_loader.py

import os
from pathlib import Path
from typing import List, Dict

from pypdf import PdfReader
from docx import Document


class FileLoader:
    def __init__(self, folder_path: str):
        self.folder_path = folder_path

    def _load_txt(self, file_path: str) -> List[Dict]:
        with open(file_path, "r", encoding="utf-8") as f:
            text = f.read()
        return [{"text": text, "page": -1}]

    def _load_pdf(self, file_path: str) -> List[Dict]:
        reader = PdfReader(file_path)
        pages = []

        for i, page in enumerate(reader.pages, start=1):
            text = page.extract_text() or ""
            if text.strip():
                pages.append({
                    "text": text,
                    "page": i,
                })

        return pages

    def _load_docx(self, file_path: str) -> List[Dict]:
        doc = Document(file_path)
        parts = []
        for p in doc.paragraphs:
            t = (p.text or "").strip()
            if t:
                parts.append(t)

        text = "\n\n".join(parts)
        return [{"text": text, "page": -1}]

    def load_files(self) -> List[Dict]:
        """
        Returns list like:
        [
          {"text": "...", "source": "paper.pdf", "type": "pdf", "page": 1},
          {"text": "...", "source": "paper.pdf", "type": "pdf", "page": 2},
        ]
        """
        documents: List[Dict] = []
        folder = Path(self.folder_path)

        if not folder.exists():
            return documents

        for filename in os.listdir(self.folder_path):
            file_path = folder / filename
            if not file_path.is_file():
                continue

            lower = filename.lower()

            try:
                if lower.endswith(".txt"):
                    parts = self._load_txt(str(file_path))
                    for item in parts:
                        documents.append({
                            "text": item["text"],
                            "source": filename,
                            "type": "txt",
                            "page": item["page"],
                        })

                elif lower.endswith(".pdf"):
                    parts = self._load_pdf(str(file_path))
                    for item in parts:
                        documents.append({
                            "text": item["text"],
                            "source": filename,
                            "type": "pdf",
                            "page": item["page"],
                        })

                elif lower.endswith(".docx"):
                    parts = self._load_docx(str(file_path))
                    for item in parts:
                        documents.append({
                            "text": item["text"],
                            "source": filename,
                            "type": "docx",
                            "page": item["page"],
                        })

            except Exception as e:
                print(f"Skipped {filename} due to error: {e}")

        return documents

    def load_text_files(self):
        return [d for d in self.load_files() if d.get("type") == "txt"]
        
'''


import os
from pathlib import Path
from typing import List, Dict

from pypdf import PdfReader
from docx import Document


class FileLoader:
    def __init__(self, folder_path: str):
        self.folder_path = folder_path

    def _load_txt(self, file_path: str) -> List[Dict]:
        with open(file_path, "r", encoding="utf-8") as f:
            text = f.read()
        return [{"text": text, "page": -1}]

    def _load_pdf(self, file_path: str) -> List[Dict]:
        reader = PdfReader(file_path)
        pages = []

        for i, page in enumerate(reader.pages, start=1):
            text = page.extract_text() or ""
            text = text.strip()
            if text:
                pages.append({"text": text, "page": i})

        return pages

    def _load_docx(self, file_path: str) -> List[Dict]:
        doc = Document(file_path)
        parts = []

        for p in doc.paragraphs:
            t = (p.text or "").strip()
            if t:
                parts.append(t)

        text = "\n\n".join(parts)
        return [{"text": text, "page": -1}]

    def load_files(self) -> List[Dict]:
        documents: List[Dict] = []
        folder = Path(self.folder_path)

        if not folder.exists():
            return documents

        for filename in os.listdir(self.folder_path):
            file_path = folder / filename
            if not file_path.is_file():
                continue

            lower = filename.lower()

            try:
                if lower.endswith(".txt"):
                    parts = self._load_txt(str(file_path))
                    for item in parts:
                        documents.append(
                            {
                                "text": item["text"],
                                "source": filename,
                                "type": "txt",
                                "page": item["page"],
                            }
                        )

                elif lower.endswith(".pdf"):
                    parts = self._load_pdf(str(file_path))
                    for item in parts:
                        documents.append(
                            {
                                "text": item["text"],
                                "source": filename,
                                "type": "pdf",
                                "page": item["page"],
                            }
                        )

                elif lower.endswith(".docx"):
                    parts = self._load_docx(str(file_path))
                    for item in parts:
                        documents.append(
                            {
                                "text": item["text"],
                                "source": filename,
                                "type": "docx",
                                "page": item["page"],
                            }
                        )

            except Exception as e:
                print(f"Skipped {filename} due to error: {e}")

        return documents

    def load_text_files(self):
        return [d for d in self.load_files() if d.get("type") == "txt"]