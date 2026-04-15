from io import BytesIO

import pdfplumber
from docx import Document


class FileParserService:
    @staticmethod
    def parse_txt(content: bytes) -> str:
        return content.decode("utf-8", errors="ignore")

    @staticmethod
    def parse_pdf(content: bytes) -> str:
        text_parts = []

        with pdfplumber.open(BytesIO(content)) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    text_parts.append(page_text)

        return "\n".join(text_parts).strip()

    @staticmethod
    def parse_docx(content: bytes) -> str:
        document = Document(BytesIO(content))
        return "\n".join(
            paragraph.text for paragraph in document.paragraphs if paragraph.text
        ).strip()

    @staticmethod
    def parse_file(filename: str, content: bytes) -> str:
        lower_name = filename.lower()

        if lower_name.endswith(".txt"):
            return FileParserService.parse_txt(content)

        if lower_name.endswith(".pdf"):
            return FileParserService.parse_pdf(content)

        if lower_name.endswith(".docx"):
            return FileParserService.parse_docx(content)

        raise ValueError("Поддерживаются только файлы TXT, PDF и DOCX")