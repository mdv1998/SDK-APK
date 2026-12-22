#!/usr/bin/env python3
"""Static SDK signature scanner for APK files and JADX output directories.

Uses only Python's standard library. It does not execute or install APKs.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import zipfile
import zlib
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, asdict
from functools import lru_cache
from pathlib import Path
from typing import Any

TEXT_SUFFIXES = {".xml", ".txt", ".java", ".kt", ".smali", ".json", ".properties", ".gradle"}

DEX_NAME = re.compile(r"classes(?:[2-9]|[1-9][0-9]+)?\.dex")
NATIVE_PATH = re.compile(r"lib/[^/]+/[^/]+\.so")
FIXTURE_MARKER = b"<!-- TRAINING FIXTURE ONLY; NOT A REAL ANDROID MANIFEST -->"
SIGNATURE_FIELDS = ("package_prefixes", "manifest_signatures", "native_libs")
INPUT_LABELS = {
    "synthetic_fixture": "синтетический образец",
    "apk_archive": "архив APK",
    "jadx_directory": "каталог JADX",
}


@dataclass
class Match:
    sdk_id: str
    sdk_name: str
    category: str
    confidence: str
    evidence: list[str]


def load_database(path: Path) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("sdks"), list) or not data["sdks"]:
        raise ValueError("В базе должен быть непустой массив 'sdks'.")

    seen_ids = set()
    for i, sdk in enumerate(data["sdks"], 1):
        if not isinstance(sdk, dict):
            raise ValueError(f"SDK #{i}: ожидается объект.")
        for field in ("id", "name", "category"):
            value = sdk.get(field)
            if not isinstance(value, str) or not value.strip() or value != value.strip():
                raise ValueError(f"SDK #{i}: поле '{field}' должно быть непустой строкой без крайних пробелов.")
        sdk_id = sdk["id"]
        if sdk_id in seen_ids:
            raise ValueError(f"SDK #{i}: повтор идентификатора '{sdk_id}'.")
        seen_ids.add(sdk_id)

        for field in SIGNATURE_FIELDS:
            values = sdk.get(field)
            if not isinstance(values, list) or any(
                not isinstance(value, str) or not value.strip() or value != value.strip()
                for value in values
            ):
                raise ValueError(f"SDK '{sdk_id}': поле '{field}' должно быть массивом непустых строк.")
            if len(values) != len(set(values)):
                raise ValueError(f"SDK '{sdk_id}': повтор сигнатуры в '{field}'.")
        if not any(sdk[field] for field in SIGNATURE_FIELDS):
            raise ValueError(f"SDK '{sdk_id}': требуется хотя бы одна сигнатура.")
    return data["sdks"]


@lru_cache(maxsize=1024)
def package_patterns(prefix: str, *, dex: bool = False) -> tuple[re.Pattern[bytes], ...]:
    # DEX stores class descriptors like Lcom/example/sdk/Client;.
    dotted = prefix.encode("utf-8")
    slashed = dotted.replace(b".", b"/")
    right = rb"(?=[./;$\x00\s<>\"'(),:\[\]=]|$)"
    patterns = []
    for form in dict.fromkeys((dotted, slashed)):
        literal = re.escape(form)
        # Keep the literal first so the regex can skip directly to candidate offsets.
        patterns.append(re.compile(literal + rb"(?<![A-Za-z0-9_.$/]" + literal + rb")" + right))
    if dex:
        patterns.append(re.compile(rb"L" + re.escape(slashed) + rb"(?=/[^;\x00\s]+;)"))
    return tuple(patterns)


def matching_prefixes(blob: bytes, prefixes: list[str], *, dex: bool = False) -> Iterator[str]:
    for prefix in prefixes:
        if any(pattern.search(blob) for pattern in package_patterns(prefix, dex=dex)):
            yield prefix


def scan_apk(path: Path, sdks: list[dict[str, Any]]) -> list[Match]:
    return inspect_apk(path, sdks)[0]


def inspect_apk(path: Path, sdks: list[dict[str, Any]]) -> tuple[list[Match], str]:
    evidence: dict[str, set[str]] = {sdk["id"]: set() for sdk in sdks}
    kind = "apk_archive"
    try:
        with zipfile.ZipFile(path) as archive:
            if "AndroidManifest.xml" not in archive.namelist():
                raise ValueError("в архиве отсутствует AndroidManifest.xml")
            for member in archive.infolist():
                name = member.filename
                is_manifest = name == "AndroidManifest.xml"
                is_dex = DEX_NAME.fullmatch(name) is not None
                is_native = NATIVE_PATH.fullmatch(name) is not None
                if not (is_manifest or is_dex or is_native):
                    continue
                try:
                    blob = archive.read(member)
                except (OSError, RuntimeError, zipfile.BadZipFile, zlib.error) as exc:
                    raise ValueError(f"не удалось прочитать {name}: {exc}") from exc
                if is_manifest and blob.lstrip().startswith(FIXTURE_MARKER):
                    kind = "synthetic_fixture"

                for sdk in sdks:
                    found = evidence[sdk["id"]]
                    if is_manifest:
                        for signature in sdk["manifest_signatures"]:
                            if any(signature.encode(encoding) in blob for encoding in ("utf-8", "utf-16le")):
                                found.add(f"manifest: {signature}")
                    elif is_dex:
                        for prefix in matching_prefixes(blob, sdk["package_prefixes"], dex=True):
                            found.add(f"dex package: {prefix}")
                        for signature in sdk["manifest_signatures"]:
                            if signature.encode("utf-8") in blob:
                                found.add(f"dex signature: {signature}")
                    elif name.rsplit("/", 1)[-1] in sdk["native_libs"]:
                        found.add(f"native library: {name}")
    except (ValueError, zipfile.BadZipFile, OSError) as exc:
        raise ValueError(f"Не удалось прочитать APK {path.name}: {exc}") from exc
    return build_matches(sdks, evidence), kind


def scan_jadx_dir(path: Path, sdks: list[dict[str, Any]]) -> list[Match]:
    if not path.is_dir():
        raise ValueError(f"Не найдена папка JADX: {path}")
    evidence: dict[str, set[str]] = {sdk["id"]: set() for sdk in sdks}
    for file in path.rglob("*"):
        if not file.is_file():
            continue
        relative_path = file.relative_to(path)
        if file.suffix == ".so":
            for sdk in sdks:
                if file.name in sdk["native_libs"]:
                    evidence[sdk["id"]].add(f"native library: {relative_path}")
        elif file.suffix.lower() in TEXT_SUFFIXES:
            try:
                blob = file.read_bytes()
            except OSError as exc:
                raise ValueError(f"Не удалось прочитать файл JADX {relative_path}: {exc}") from exc
            for sdk in sdks:
                found = evidence[sdk["id"]]
                for prefix in matching_prefixes(blob, sdk["package_prefixes"]):
                    found.add(f"source package: {prefix} ({relative_path})")
                for signature in sdk["manifest_signatures"]:
                    if signature.encode("utf-8") in blob:
                        found.add(f"manifest/source signature: {signature}")
    return build_matches(sdks, evidence)


def build_matches(sdks: list[dict[str, Any]], evidence: dict[str, set[str]]) -> list[Match]:
    results = []
    for sdk in sdks:
        found = sorted(evidence[sdk["id"]])
        if not found:
            continue
        strong = any(item.startswith(("dex package:", "source package:", "manifest:", "manifest/source signature:")) for item in found)
        results.append(Match(
            sdk_id=sdk["id"],
            sdk_name=sdk["name"],
            category=sdk["category"],
            confidence="high" if strong else "medium",
            evidence=found,
        ))
    return results



def scan_input(path: Path, kind: str, sdks: list[dict[str, Any]]) -> dict[str, Any]:
    if kind == "jadx_directory":
        matches = scan_jadx_dir(path, sdks)
        name = path.name
    else:
        matches, kind = inspect_apk(path, sdks)
        name = path.stem
    print(f"[OK] {path.name} ({INPUT_LABELS[kind]}): найдено SDK — {len(matches)}")
    return {
        "app_name": name,
        "source": str(path),
        "sdk_count": len(matches),
        "detected_sdks": [match.sdk_id for match in matches],
        "matches": [asdict(match) for match in matches],
        "input_kind": kind,
    }


def write_reports(out_dir: Path, rows: list[dict[str, Any]], summary: list[str]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "sdk_detection.json").write_text(
        json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    with (out_dir / "sdk_detection.csv").open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.writer(file)
        writer.writerow([
            "app_name", "source", "sdk_count", "sdk_id", "sdk_name", "category",
            "confidence", "evidence", "input_kind",
        ])
        for row in rows:
            prefix = [row["app_name"], row["source"], row["sdk_count"]]
            kind = row["input_kind"]
            if not row["matches"]:
                writer.writerow(prefix + ["", "", "", "", "Совпадений по текущей базе не найдено", kind])
            for match in row["matches"]:
                writer.writerow(prefix + [
                    match["sdk_id"], match["sdk_name"], match["category"],
                    match["confidence"], " | ".join(match["evidence"]), kind,
                ])
    (out_dir / "summary.md").write_text("\n".join(summary) + "\n", encoding="utf-8")


def summary_header(rows: list[dict[str, Any]]) -> list[str]:
    total = sum(row["sdk_count"] for row in rows)
    fixtures = sum(row["input_kind"] == "synthetic_fixture" for row in rows)
    summary = [
        "# Результаты статического поиска SDK", "",
        f"Обработано объектов: **{len(rows)}**",
        f"Совпадений SDK: **{total}**",
        f"Синтетических образцов: **{fixtures}**",
        "", "## По входным объектам", "",
    ]
    for row in rows:
        kind = INPUT_LABELS[row["input_kind"]]
        summary.append(f"- **{row['app_name']}** ({kind}) — {row['sdk_count']} SDK")
    return summary


LIMITATIONS = [
    "", "## Ограничения", "",
    "Результаты синтетических образцов показывают работу детектора на заложенных сигнатурах. "
    "Для архивов APK анализатор регистрирует совпадения с базой и не удостоверяет происхождение файла. "
    "Пропуски возможны при обфускации, динамической загрузке, неполной базе или анализе отдельных split APK. "
    "Уровни уверенности описывают тип свидетельства. Нативное имя или сигнатура только в DEX требуют ручной проверки.",
]


def build_summary(rows: list[dict[str, Any]]) -> list[str]:
    categories = Counter(match["category"] for row in rows for match in row["matches"])
    summary = summary_header(rows) + ["", "## Совпадения по категориям", ""]
    if not categories:
        summary.append("Совпадений нет.")
    for category, count in sorted(categories.items(), key=lambda item: (-item[1], item[0])):
        summary.append(f"- {category} — {count}")
    return summary + LIMITATIONS


def main() -> int:
    parser = argparse.ArgumentParser(description="Поиск сторонних SDK по сигнатурам из JSON-базы.")
    parser.add_argument("--apk-dir", default="apk", help="Папка с APK (по умолчанию: apk)")
    parser.add_argument("--jadx-dir", default="", help="Необязательно: папка с результатами декомпиляции JADX")
    parser.add_argument("--db", default="sdk_database.json", help="JSON-база SDK")
    parser.add_argument("--out", default="results", help="Папка для отчётов")
    args = parser.parse_args()

    db_path = Path(args.db)
    apk_dir = Path(args.apk_dir)
    out_dir = Path(args.out)
    if not db_path.is_file():
        print(f"ОШИБКА: не найдена база: {db_path}", file=sys.stderr)
        return 2
    if not apk_dir.is_dir() and not args.jadx_dir:
        print(f"ОШИБКА: не найдена папка APK: {apk_dir}", file=sys.stderr)
        return 2

    try:
        sdks = load_database(db_path)
        inputs = [(path, "apk_archive") for path in sorted(apk_dir.glob("*.apk"))]
        if args.jadx_dir:
            inputs.append((Path(args.jadx_dir), "jadx_directory"))
        if not inputs:
            print("APK не найдены. Укажите папку с APK или каталог JADX.", file=sys.stderr)
            return 1
        rows = [scan_input(path, kind, sdks) for path, kind in inputs]
        write_reports(out_dir, rows, build_summary(rows))
        print(f"\nОтчёты сохранены в: {out_dir.resolve()}")
        return 0
    except (ValueError, OSError) as exc:
        print(f"ОШИБКА: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
