"""Extract a local résumé draft for the user's review."""

from io import BytesIO
import re
import subprocess
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile


HEADINGS = {
    "summary": "summary", "professional summary": "summary", "profile": "summary",
    "experience": "work_history", "work experience": "work_history",
    "professional experience": "work_history", "employment history": "work_history",
    "education": "education", "skills": "skills", "technical skills": "skills",
    "certifications": "certifications", "projects": "projects",
}
WORK_FIELDS = ("source", "employer", "title", "dates")
SENSITIVE = re.compile(
    r"\b\d{3}-\d{2}-\d{4}\b|"
    r"\b(?:date of birth|dob|ssn|social security number|passport number|"
    r"driver.s licen[cs]e number|bank account number|password|mfa code)\s*[:=]",
    re.IGNORECASE,
)


def check_sensitive(text):
    if SENSITIVE.search(text):
        raise ValueError("Remove sensitive identifiers and credentials before intake.")


def extract(document, extension):
    if extension == ".docx":
        namespace = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
        try:
            with ZipFile(BytesIO(document)) as archive:
                entry = archive.getinfo("word/document.xml")
                if entry.file_size > 10_000_000:
                    raise ValueError("The Word document text is too large.")
                root = ElementTree.fromstring(archive.read(entry))
        except (BadZipFile, KeyError, ElementTree.ParseError, RuntimeError) as exc:
            raise ValueError("Could not read this Word document.") from exc
        text = "\n".join("".join(node.text or "" for node in paragraph.findall(".//w:t", namespace))
                         for paragraph in root.findall(".//w:p", namespace))
    elif extension == ".pdf":
        try:
            result = subprocess.run(
                ["pdftotext", "-layout", "-enc", "UTF-8", "-", "-"],
                input=document, capture_output=True, check=True, timeout=15,
            )
        except FileNotFoundError as exc:
            raise ValueError("PDF import requires pdftotext on PATH.") from exc
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
            raise ValueError("Could not extract PDF text. Check whether the PDF is encrypted.") from exc
        text = result.stdout.decode("utf-8")
    elif extension == ".txt":
        text = document.decode("utf-8-sig")
    else:
        raise ValueError("Import a .txt, .docx, or .pdf résumé.")
    if not text.strip():
        raise ValueError("The résumé has no extractable text. Scanned PDFs require local OCR.")
    check_sensitive(text)
    return text


def parse(text):
    draft = {name: [] for name in ("contact", *dict.fromkeys(HEADINGS.values()), "unclassified")}
    section = "unclassified"
    for line in map(str.strip, text.splitlines()):
        if not line:
            continue
        heading = HEADINGS.get(line.rstrip(":").casefold())
        if heading:
            section = heading
        elif section == "unclassified" and re.search(r"@|https?://|linkedin\.com|\+?\d[\d ().-]{7,}\d", line):
            draft["contact"].append(line)
        elif section == "work_history":
            if re.match(r"^[-•*]\s+", line) and draft[section]:
                draft[section][-1]["bullets"].append(re.sub(r"^[-•*]\s+", "", line))
            else:
                entry = dict.fromkeys(WORK_FIELDS, "")
                entry.update(source=line, bullets=[])
                parts = [part.strip() for part in line.split("|")]
                if len(parts) == 3 and re.search(r"\b(?:19|20)\d{2}\b", parts[2]):
                    entry.update(title=parts[0], employer=parts[1], dates=parts[2])
                draft[section].append(entry)
        else:
            draft[section].append(line)
    return draft


def validate_draft(draft):
    if not isinstance(draft, dict) or draft.keys() != parse("").keys():
        raise ValueError("Keep the sections shown in the intake preview.")
    for section, lines in draft.items():
        if not isinstance(lines, list):
            raise ValueError("Résumé sections must be lists.")
        if section != "work_history":
            if not all(isinstance(line, str) for line in lines):
                raise ValueError("Résumé section lists must contain strings.")
            continue
        for entry in lines:
            if (not isinstance(entry, dict) or entry.keys() != {*WORK_FIELDS, "bullets"}
                    or not all(isinstance(entry[field], str) for field in WORK_FIELDS)
                    or not isinstance(entry["bullets"], list)
                    or not all(isinstance(bullet, str) for bullet in entry["bullets"])):
                raise ValueError("Keep the work-history fields shown in the preview.")
