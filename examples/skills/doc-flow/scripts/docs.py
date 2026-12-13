"""CLI para documentos ya registrados en el repositorio de ejemplo."""
import argparse
import json
from pathlib import Path
import re


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["brief", "stage-plan", "close"])
    parser.add_argument("id")
    args = parser.parse_args()
    index = Path("docs/queue.json")
    items = json.loads(index.read_text(encoding="utf-8"))
    item = next((entry for entry in items if entry["id"] == args.id), None)
    if not item or not re.fullmatch(r"[a-z0-9-]+", args.id):
        parser.error("Documento desconocido")

    guide = index.parent / args.id / "guide.md"
    text = guide.read_text(encoding="utf-8").strip()
    written = bool(text) and "PENDIENTE" not in text
    if args.command == "brief":
        return {**item, "file": str(guide), "written": written}
    if args.command == "stage-plan":
        # El ejemplo solo modifica archivos versionados. El Board los añade con git add --update.
        return {"stage": []}
    if not written:
        parser.error("Falta completar la guía")
    item["status"] = "done"
    index.write_text(json.dumps(items, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"status": "done"}


if __name__ == "__main__":
    print(json.dumps(main(), ensure_ascii=False))
