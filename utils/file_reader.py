"""Извлечение текста из файлов данных для передачи в AI.

Files API на используемом прокси принимает только PDF, поэтому содержимое
остальных форматов читаем локально и отправляем модели как текст.
"""

from __future__ import annotations

import zipfile
from pathlib import Path
from xml.etree import ElementTree

DEFAULT_MAX_CHARS = 200_000


def _local_name(tag: str) -> str:
    """Возвращает имя XML-тега без namespace."""
    return tag.rsplit("}", 1)[-1]


def _read_text_file(path: Path) -> str:
    for encoding in ("utf-8-sig", "utf-8", "cp1251"):
        try:
            return path.read_text(encoding=encoding)
        except UnicodeDecodeError:
            continue
    return path.read_text(encoding="utf-8", errors="replace")


def _extract_odt(path: Path) -> str:
    with zipfile.ZipFile(path) as archive:
        xml = archive.read("content.xml")

    root = ElementTree.fromstring(xml)
    lines: list[str] = []

    def paragraph_text(element: ElementTree.Element) -> str:
        return "".join(element.itertext()).strip()

    def walk(element: ElementTree.Element) -> None:
        name = _local_name(element.tag)

        if name in ("p", "h"):
            lines.append(paragraph_text(element))
            return

        if name == "table-row":
            cells = [
                paragraph_text(cell)
                for cell in element
                if _local_name(cell.tag) in ("table-cell", "covered-table-cell")
            ]
            lines.append(" | ".join(cells))
            return

        for child in element:
            walk(child)

    walk(root)
    return "\n".join(line for line in lines if line.strip())


def _odt_cell_text(cell: ElementTree.Element) -> str:
    """Текст ячейки ODT: все абзацы через пробел."""
    paragraphs = [
        "".join(paragraph.itertext()).strip()
        for paragraph in cell.iter()
        if _local_name(paragraph.tag) in ("p", "h")
    ]
    return " ".join(part for part in paragraphs if part).strip()


def _odt_row_cells(row: ElementTree.Element) -> list[str]:
    """Ячейки строки с учётом объединения по number-columns-repeated."""
    cells: list[str] = []
    for cell in row:
        if _local_name(cell.tag) not in ("table-cell", "covered-table-cell"):
            continue
        text = _odt_cell_text(cell)
        repeated = int(cell.get(
            "{urn:oasis:names:tc:opendocument:xmlns:table:1.0}number-columns-repeated",
            "1",
        ))
        cells.extend([text] * repeated)
    return cells


def extract_odt_services(path: str | Path) -> list[dict[str, str]]:
    """Детерминированно извлекает услуги из таблиц ODT.

    Ищет таблицы с заголовками «Код», «Наименование», «Цена» и возвращает
    строки с непустым кодом в виде списка словарей code/name/price.
    """
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"Файл не найден: {path}")

    with zipfile.ZipFile(path) as archive:
        xml = archive.read("content.xml")

    root = ElementTree.fromstring(xml)
    services: list[dict[str, str]] = []
    columns: dict[str, int] | None = None

    for table in root.iter():
        if _local_name(table.tag) != "table":
            continue

        for row in table:
            if _local_name(row.tag) != "table-row":
                continue

            cells = _odt_row_cells(row)
            if not cells:
                continue

            normalized = [cell.lower() for cell in cells]
            code_col = next(
                (i for i, cell in enumerate(normalized) if "код" in cell),
                None,
            )
            name_col = next(
                (i for i, cell in enumerate(normalized) if "наимен" in cell),
                None,
            )
            if code_col is not None and name_col is not None:
                price_col = next(
                    (
                        i
                        for i, cell in enumerate(normalized)
                        if "цена" in cell or "руб" in cell
                    ),
                    None,
                )
                columns = {
                    "code": code_col,
                    "name": name_col,
                    **({"price": price_col} if price_col is not None else {}),
                }
                continue

            if columns is None:
                continue

            code = cells[columns["code"]].strip() if columns["code"] < len(cells) else ""
            if not code:
                continue

            name = cells[columns["name"]].strip() if columns["name"] < len(cells) else ""
            item = {"code": code, "name": name}
            if "price" in columns and columns["price"] < len(cells):
                item["price"] = cells[columns["price"]].strip()
            services.append(item)

    if not services:
        raise ValueError(f"В таблицах ODT не найдены услуги: {path}")
    return services


def _extract_docx(path: Path) -> str:
    with zipfile.ZipFile(path) as archive:
        xml = archive.read("word/document.xml")

    root = ElementTree.fromstring(xml)
    lines: list[str] = []
    for paragraph in root.iter():
        if _local_name(paragraph.tag) == "p":
            lines.append("".join(paragraph.itertext()).strip())
    return "\n".join(line for line in lines if line)


def _extract_excel(path: Path) -> str:
    import pandas as pd

    sheets = pd.read_excel(path, sheet_name=None, dtype=str)
    blocks: list[str] = []
    for name, frame in sheets.items():
        blocks.append(f"# Лист: {name}")
        blocks.append(frame.fillna("").to_csv(index=False, sep="|"))
    return "\n".join(blocks)


def _extract_pdf(path: Path) -> str:
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise RuntimeError(
            "Для чтения PDF установите пакет pypdf: pip install pypdf"
        ) from exc

    reader = PdfReader(str(path))
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def extract_text(path: str | Path, max_chars: int = DEFAULT_MAX_CHARS) -> str:
    """Возвращает текст файла, поддерживая ODT, DOCX, CSV, XLS(X), PDF, TXT."""
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"Файл не найден: {path}")

    extension = path.suffix.lower()
    if extension == ".odt":
        text = _extract_odt(path)
    elif extension == ".docx":
        text = _extract_docx(path)
    elif extension == ".pdf":
        text = _extract_pdf(path)
    elif extension in (".xlsx", ".xls"):
        text = _extract_excel(path)
    elif extension in (".csv", ".txt", ".json", ".xml"):
        text = _read_text_file(path)
    else:
        raise ValueError(f"Неподдерживаемый формат файла: {extension}")

    text = text.strip()
    if not text:
        raise ValueError(f"Не удалось извлечь текст из файла: {path}")

    if max_chars and len(text) > max_chars:
        text = text[:max_chars] + "\n\n... [текст обрезан из-за размера]"
    return text
