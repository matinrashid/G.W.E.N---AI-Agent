# ---------------------------------------------------------------
# tools.py: verktyg som G.W.E.N får använda, med säkerhetsregler.
# Ren Python: inget här pratar med modellen, så allt går att testa
# med vanliga tester.
# ---------------------------------------------------------------
import json
import logging
from pathlib import Path

log = logging.getLogger("gwen.tools")

FILES_ROOT = Path.home() / "gwen-files"     # den ENDA mapp modellen får läsa ur
MAX_BYTES = 100_000                         # största tillåtna filstorlek
ALLOWED_SUFFIXES = {".txt", ".md", ".csv", ".json"}
MAX_LISTED = 200


class ToolError(Exception):
    """Ett fel vi själva räknar med (t.ex. förbjuden sökväg). Meddelandet visas för modellen."""


def _safe_path(name, root):
    """Gör om ett filnamn till en säker sökväg INUTI root, annars ToolError."""
    if not isinstance(name, str) or not name.strip():
        raise ToolError("File name must be a non-empty string.")
    root = root.resolve()
    # resolve() tolkar bort ".." och följer symlänkar, så vi kontrollerar den VERKLIGA platsen.
    # En absolut sökväg ("/etc/passwd") ersätter root helt, men fångas av samma kontroll.
    candidate = (root / name).resolve()
    if candidate != root and root not in candidate.parents:
        raise ToolError("Access denied: path is outside the allowed folder.")
    relative = candidate.relative_to(root)
    if any(part.startswith(".") for part in relative.parts):
        raise ToolError("Access denied: hidden files are not allowed.")
    return candidate


def list_files(root=FILES_ROOT):
    """Listar tillåtna filer (relativa namn), en per rad."""
    root = Path(root).resolve()
    if not root.is_dir():
        raise ToolError("The allowed folder does not exist.")
    names = []
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root)
        if path.is_symlink() or any(part.startswith(".") for part in relative.parts):
            continue
        if path.is_file() and path.suffix.lower() in ALLOWED_SUFFIXES:
            names.append(relative.as_posix())
    return "\n".join(names[:MAX_LISTED]) or "(no files)"


def read_file(name, root=FILES_ROOT):
    """Läser en textfil. Innehållet lindas in i taggar så att det syns att det är DATA."""
    root = Path(root)
    path = _safe_path(name, root)
    if not path.is_file():
        raise ToolError("File not found.")
    if path.suffix.lower() not in ALLOWED_SUFFIXES:
        raise ToolError(f"File type not allowed. Allowed: {', '.join(sorted(ALLOWED_SUFFIXES))}")
    if path.stat().st_size > MAX_BYTES:
        raise ToolError("File is too large.")
    text = path.read_text(encoding="utf-8", errors="replace")
    relative = path.relative_to(root.resolve()).as_posix()
    return f'<file name="{relative}">\n{text}\n</file>'


# Register: verktygsnamn -> funktion. Modellen kan bara be om det som står här.
TOOLS = {"list_files": list_files, "read_file": read_file}

# Beskrivningen modellen får se (samma format som OpenAI använder, och Ollama förstår).
TOOL_SCHEMAS = [
    {"type": "function", "function": {
        "name": "list_files",
        "description": "List the text files the user has made available to you.",
        "parameters": {"type": "object", "properties": {}},
    }},
    {"type": "function", "function": {
        "name": "read_file",
        "description": "Read one text file by its name, exactly as shown by list_files.",
        "parameters": {
            "type": "object",
            "properties": {"name": {"type": "string", "description": "File name exactly as returned by list_files"}},
            "required": ["name"],
        },
    }},
]


def run_tool(name, arguments, root=FILES_ROOT):
    """Kör ett verktyg som modellen bett om. Returnerar ALLTID en sträng, kraschar aldrig."""
    func = TOOLS.get(name)
    if func is None:
        result, ok = f"Error: unknown tool '{name}'.", False
    else:
        try:
            # root skickas av OSS. Försöker modellen själv skicka "root" blir det TypeError (nedan).
            result, ok = func(root=root, **(arguments or {})), True
        except ToolError as e:
            result, ok = f"Error: {e}", False
        except TypeError:
            result, ok = "Error: invalid arguments for this tool.", False
    log.info(json.dumps({"tool": name, "args": arguments, "ok": ok}, ensure_ascii=False))
    return result