"""Document and compare the structure of SQLite databases, without reading rows."""
from __future__ import annotations

import argparse
import difflib
import html
import json
from pathlib import Path
import sqlite3
import sys


def inspect(path: Path) -> list[dict]:
    """Read metadata inside a single snapshot. Never execute stored DDL."""
    uri = path.resolve(strict=True).as_uri() + "?mode=ro"
    if not path.is_file() or path.stat().st_size < 100:
        raise ValueError(f"Ожидался файл SQLite с заголовком: {path}")
    con = sqlite3.connect(uri, uri=True)
    con.row_factory = sqlite3.Row
    try:
        con.execute("PRAGMA query_only=ON")
        con.execute("PRAGMA trusted_schema=OFF")
        con.execute("BEGIN")
        objects = []
        for record in con.execute("""
            SELECT type, name, tbl_name AS owner, sql
            FROM main.sqlite_schema
            WHERE name NOT GLOB 'sqlite_*' AND sql IS NOT NULL
            ORDER BY type, name
        """):
            obj = dict(record)
            if obj["type"] in ("table", "view"):
                for field, pragma in (("columns", "table_xinfo"),
                                      ("relations", "foreign_key_list"),
                                      ("indexes", "index_list")):
                    # Bind the object name. It can contain quotes or punctuation.
                    rows = con.execute(f"SELECT * FROM pragma_{pragma}(?, 'main')", (obj["name"],))
                    obj[field] = [dict(row) for row in rows]
            objects.append(obj)
        return objects
    finally:
        con.close()


def code(value) -> str:
    """Escape Markdown table delimiters, HTML and inline Markdown syntax."""
    if value is None:
        return "—"
    clean = html.escape(str(value), quote=False)
    clean = "".join(f"&#{ord(c)};" if c in "|_*~`[]\\" else c for c in clean)
    return "<code>" + " ".join(clean.splitlines()) + "</code>"


def markdown(objects: list[dict]) -> str:
    tables = [o for o in objects if o["type"] in ("table", "view")]
    out = ["# SQLite Atlas", "",
           f"Таблицы и представления · **{len(tables)}**  ",
           f"Всего объектов без системных · **{len(objects)}**", ""]
    for obj in tables:
        kind = "Таблица" if obj["type"] == "table" else "Представление"
        out += [f'## {kind} {code(obj["name"])}', "",
                "| Поле | Тип | PK | NOT NULL | По умолчанию | Вид |",
                "| --- | --- | ---: | :---: | --- | --- |"]
        for col in obj["columns"]:
            flag = {0: "обычное", 1: "скрытое", 2: "выражение", 3: "хранимое"}[col["hidden"]]
            out.append("| {} | {} | {} | {} | {} | {} |".format(
                code(col["name"]), code(col["type"] or None), col["pk"] or "—",
                "да" if col["notnull"] else "—", code(col["dflt_value"]), flag))
        out.append("")
        for fk in obj["relations"]:
            target = code(fk["to"]) if fk["to"] is not None else "PK"
            out.append(f'- FK {fk["id"]}.{fk["seq"]} · {code(fk["from"])} → '
                       f'{code(fk["table"])}.{target} · ON DELETE {code(fk["on_delete"])}'
                       f' · ON UPDATE {code(fk["on_update"])}')
        for ix in obj["indexes"]:
            tags = [t for k, t in (("unique", "UNIQUE"), ("partial", "частичный")) if ix[k]]
            out.append("- Индекс " + code(ix["name"]) + (" · " + ", ".join(tags) if tags else ""))
        for trig in objects:
            if trig["type"] == "trigger" and trig["owner"] == obj["name"]:
                out.append("- Триггер " + code(trig["name"]))
        out.append("")
    out += ["## Определения SQL", ""]
    for obj in objects:
        # Indent rather than using a fenced block, as SQL may include backticks.
        out.extend("    " + line for line in obj["sql"].splitlines())
        out.append("")
    return "\n".join(out).rstrip() + "\n"


def difference(before: list[dict], after: list[dict]) -> str:
    def definitions(objects):
        return {(obj["type"], obj["name"]): obj["sql"] for obj in objects}

    old, new = definitions(before), definitions(after)
    output = []
    for key in sorted(old.keys() | new.keys()):
        if old.get(key) == new.get(key):
            continue
        name = key[0].upper() + " " + json.dumps(key[1], ensure_ascii=False)
        status = "+" if key not in old else "-" if key not in new else "~"
        output.append(f"{status} {name}")
        output.extend(difflib.unified_diff(old.get(key, "").splitlines(), new.get(key, "").splitlines(),
                                           fromfile="before", tofile="after", lineterm=""))
    return "\n".join(output)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    show = commands.add_parser("show", help="Документация в Markdown или JSON")
    show.add_argument("database", type=Path)
    show.add_argument("--json", action="store_true", help="Машиночитаемый результат")
    diff = commands.add_parser("diff", help="Сравнить определения SQL")
    diff.add_argument("before", type=Path)
    diff.add_argument("after", type=Path)
    try:
        args = parser.parse_args(argv)
        if args.command == "show":
            result = inspect(args.database)
            if args.json:
                print(json.dumps(result, ensure_ascii=False, indent=2))
            else:
                print(markdown(result), end="")
            return 0
        text = difference(inspect(args.before), inspect(args.after))
        if text:
            print(text)
            return 1
        return 0
    except (OSError, sqlite3.Error, ValueError) as exc:
        print(f"atlas: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
