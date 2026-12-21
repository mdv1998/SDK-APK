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
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any

TEXT_SUFFIXES = {".xml", ".txt", ".java", ".kt", ".smali", ".json", ".properties", ".gradle"}

@dataclass
class Match:
    sdk_id: str
    sdk_name: str
    category: str
    confidence: str
    evidence: list[str]


def load_database(path: Path) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    sdks = data.get("sdks")
    if not isinstance(sdks, list):
        raise ValueError("В sdk_database.json должен быть массив 'sdks'.")
    required = {"id", "name", "category", "package_prefixes", "manifest_signatures", "native_libs"}
    for i, sdk in enumerate(sdks, 1):
        missing = required - set(sdk)
        if missing:
            raise ValueError(f"SDK #{i}: отсутствуют поля {', '.join(sorted(missing))}")
    return sdks


def package_patterns(prefix: str) -> list[re.Pattern[bytes]]:
    # DEX/JADX can represent package names with dots or slash-separated paths.
    forms = {prefix.encode("utf-8"), prefix.replace(".", "/").encode("utf-8")}
    patterns = []
    for form in forms:
        # Avoid matching a longer unrelated package that merely starts the same way.
        patterns.append(re.compile(re.escape(form) + rb"(?=[./;$]|$)"))
    return patterns


def scan_apk(path: Path, sdks: list[dict[str, Any]]) -> list[Match]:
    evidence: dict[str, set[str]] = {sdk["id"]: set() for sdk in sdks}
    try:
        with zipfile.ZipFile(path) as archive:
            for member in archive.infolist():
                name = member.filename
                base = Path(name).name
                is_native = name.startswith("lib/") and name.endswith(".so")
                is_interesting = (
                    name == "AndroidManifest.xml"
                    or name.startswith("classes") and name.endswith(".dex")
                    or is_native
                )
                if not is_interesting:
                    continue
                try:
                    blob = archive.read(member)
                except (KeyError, RuntimeError, zipfile.BadZipFile):
                    continue
                for sdk in sdks:
                    sid = sdk["id"]
                    if name == "AndroidManifest.xml":
                        for signature in sdk["manifest_signatures"]:
                            if signature.encode("utf-8") in blob:
                                evidence[sid].add(f"manifest: {signature}")
                    if name.endswith(".dex"):
                        for prefix in sdk["package_prefixes"]:
                            if any(pattern.search(blob) for pattern in package_patterns(prefix)):
                                evidence[sid].add(f"dex package: {prefix}")
                        for signature in sdk["manifest_signatures"]:
                            if signature.encode("utf-8") in blob:
                                evidence[sid].add(f"dex signature: {signature}")
                    if is_native:
                        for lib in sdk["native_libs"]:
                            if base == lib:
                                evidence[sid].add(f"native library: {name}")
    except (zipfile.BadZipFile, OSError) as exc:
        raise ValueError(f"Не удалось прочитать APK {path.name}: {exc}") from exc
    return build_matches(sdks, evidence)


def scan_jadx_dir(path: Path, sdks: list[dict[str, Any]]) -> list[Match]:
    evidence: dict[str, set[str]] = {sdk["id"]: set() for sdk in sdks}
    files = [p for p in path.rglob("*") if p.is_file()]
    for file in files:
        base = file.name
        if base.endswith(".so"):
            for sdk in sdks:
                for lib in sdk["native_libs"]:
                    if base == lib:
                        evidence[sdk["id"]].add(f"native library: {file.relative_to(path)}")
        if file.suffix.lower() not in TEXT_SUFFIXES and file.name != "AndroidManifest.xml":
            continue
        try:
            text = file.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for sdk in sdks:
            sid = sdk["id"]
            for prefix in sdk["package_prefixes"]:
                slash = prefix.replace(".", "/")
                if re.search(r"(?<![A-Za-z0-9_])" + re.escape(prefix) + r"(?=[./;$\s<]|$)", text) or slash in text:
                    evidence[sid].add(f"source package: {prefix} ({file.relative_to(path)})")
            for signature in sdk["manifest_signatures"]:
                if signature in text:
                    evidence[sid].add(f"manifest/source signature: {signature}")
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
        out_dir.mkdir(parents=True, exist_ok=True)
        rows = []
        apk_files = sorted(apk_dir.glob("*.apk")) if apk_dir.is_dir() else []
        for apk in apk_files:
            matches = scan_apk(apk, sdks)
            rows.append({
                "app_name": apk.stem,
                "source": str(apk),
                "sdk_count": len(matches),
                "detected_sdks": [m.sdk_id for m in matches],
                "matches": [asdict(m) for m in matches],
            })
            print(f"[OK] {apk.name}: найдено SDK — {len(matches)}")

        if args.jadx_dir:
            jadx_path = Path(args.jadx_dir)
            if not jadx_path.is_dir():
                raise ValueError(f"Не найдена папка JADX: {jadx_path}")
            matches = scan_jadx_dir(jadx_path, sdks)
            rows.append({
                "app_name": jadx_path.name,
                "source": str(jadx_path),
                "sdk_count": len(matches),
                "detected_sdks": [m.sdk_id for m in matches],
                "matches": [asdict(m) for m in matches],
            })
            print(f"[OK] JADX {jadx_path.name}: найдено SDK — {len(matches)}")

        if not rows:
            print("APK не найдены. Положи файлы .apk в папку apk.", file=sys.stderr)
            return 1

        (out_dir / "sdk_detection.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
        with (out_dir / "sdk_detection.csv").open("w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(["app_name", "source", "sdk_count", "sdk_id", "sdk_name", "category", "confidence", "evidence"])
            for row in rows:
                if not row["matches"]:
                    writer.writerow([row["app_name"], row["source"], 0, "", "", "", "", "Совпадений по текущей базе не найдено"])
                for match in row["matches"]:
                    writer.writerow([row["app_name"], row["source"], row["sdk_count"], match["sdk_id"], match["sdk_name"], match["category"], match["confidence"], " | ".join(match["evidence"])])
        total = sum(row["sdk_count"] for row in rows)
        summary = ["# Результаты статического поиска SDK", "", f"Обработано объектов: **{len(rows)}**", f"Совпадений SDK: **{total}**", "", "## По приложениям", ""]
        for row in rows:
            summary.append(f"- **{row['app_name']}** — {row['sdk_count']} SDK")
        summary += ["", "## Ограничения", "", "Результат основан на совпадениях с сигнатурами из sdk_database.json. Отсутствие совпадений не доказывает отсутствие SDK: библиотека может быть переименована, обфусцирована, упакована или отсутствовать в текущей базе. Совпадение по одной нативной библиотеке отмечается как средняя уверенность и требует ручной проверки."]
        (out_dir / "summary.md").write_text("\n".join(summary) + "\n", encoding="utf-8")
        print(f"\nГотово. Отчёты сохранены в: {out_dir.resolve()}")
        return 0
    except (ValueError, json.JSONDecodeError) as exc:
        print(f"ОШИБКА: {exc}", file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
