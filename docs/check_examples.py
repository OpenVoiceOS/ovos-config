"""Compare the tables and examples of the pages with the source files.

Standard library only: the source is read as text or as an AST, never imported.
"""
import ast
import json
import re
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PKG = ROOT / "ovos_config"
DOCS = ROOT / "docs"
PAGES = [ROOT / "README.md", *sorted(DOCS.glob("*.md"))]
LEADERS = "pt-PT pt-BR es-CO fr-FR it-IT de-DE nl-NL da-DK kab hi-IN bn-IN mwr".split()

problems = []
compared = []


def check(what, documented, source):
    compared.append(what)
    if documented != source:
        problems.append(f"{what}\n  pages:  {documented}\n  source: {source}")


def text(path):
    return path.read_text(encoding="utf-8")


def tree(name):
    return ast.parse(text(PKG / name))


def conf(path):
    lines = [l for l in text(path).splitlines() if not l.lstrip().startswith(("//", "#"))]
    return json.loads("\n".join(lines))


def rows(page, heading):
    """Cells of the first table under a heading (or under the H1 when heading is None)."""
    body = text(DOCS / page)
    if heading:
        body = body.split(f"\n## {heading}\n", 1)[1].split("\n## ", 1)[0]
    found = []
    for line in body.splitlines():
        if line.startswith("|"):
            found.append([c.strip() for c in line.strip("|").split("|")])
        elif found:
            break
    return found[2:]


def ticks(cell):
    return re.findall(r"`([^`]+)`", cell)


def call_name(node):
    f = node.func
    return f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", "")


def cli_commands():
    commands = {}
    for fn in tree("__main__.py").body:
        if not isinstance(fn, ast.FunctionDef):
            continue
        decorators = [d for d in fn.decorator_list if isinstance(d, ast.Call)]
        if not any(call_name(d) == "command" for d in decorators):
            continue
        commands[fn.name] = [d for d in decorators if call_name(d) == "option"]
    return commands


def check_cli():
    commands = cli_commands()
    source = {(name, frozenset(a.value for a in opt.args))
              for name, opts in commands.items() for opt in opts}
    table = rows("cli.md", "Options") + rows("autoconfigure.md", "Options")
    documented = {(ticks(r[0])[0], frozenset(ticks(r[1]))) for r in table}
    check("command options", sorted((n, sorted(o)) for n, o in documented),
          sorted((n, sorted(o)) for n, o in source))

    platform = next(o for o in commands["autoconfigure"] if "--platform" in [a.value for a in o.args])
    choices = next(k.value for k in platform.keywords if k.arg == "type").args[0]
    choices = sorted(c.value for c in choices.elts)
    files = sorted(p.stem for p in (PKG / "recommends" / "platform").glob("*.conf"))
    check("platform choices and files", choices, files)
    documented = {ticks(r[0])[0]: sorted(ticks(r[1])) for r in rows("autoconfigure.md", "Platforms")}
    check("platform keys", documented,
          {p: sorted(conf(PKG / "recommends" / "platform" / f"{p}.conf")) for p in files})

    # every `ovos-config ...` line in a bash block uses a real command and real options
    used = 0
    for page in PAGES:
        for block in re.findall(r"```bash\n(.*?)```", text(page), re.S):
            for line in block.splitlines():
                words = line.split()
                if not words or words[0] != "ovos-config":
                    continue
                used += 1
                name = words[1]
                known = {a.value for o in commands.get(name, []) for a in o.args}
                bad = [w for w in words[2:] if w.startswith("-") and w not in known]
                if name not in commands or bad:
                    problems.append(f"{page.name}: unknown command or option in `{line}`")
    compared.append(f"{used} command lines")


def check_languages():
    recs = PKG / "recommends"
    have = {d.name: {p.stem for p in d.glob("*.conf")} for d in recs.iterdir() if d.is_dir()}
    have.pop("platform")
    tags = set().union(*have.values())
    expected = []
    for tag in LEADERS + sorted(tags - set(LEADERS)):
        row = [f"`{tag}`"]
        row += ["yes" if tag in have[p] else "-" for p in ("base", "online_stt", "offline_stt", "gpu")]
        for mode in ("offline", "online"):
            voices = [v for v in ("female", "male") if tag in have[f"{mode}_{v}"]]
            row.append(", ".join(voices) or "-")
        expected.append(row)
    documented = rows("autoconfigure.md", "Languages")
    check("language table size", len(documented), len(expected))
    for doc_row, src_row in zip(documented, expected):
        if doc_row != src_row:
            problems.append(f"language row\n  pages:  {doc_row}\n  source: {src_row}")

    modules = {}
    for part, names in have.items():
        if part == "base":
            continue
        key = "stt" if part.endswith("stt") or part == "gpu" else "tts"
        modules[part] = {conf(recs / part / f"{n}.conf")[key]["module"] for n in names}
    documented = {}
    for r in rows("autoconfigure.md", "Engines"):
        for part in ticks(r[0]):
            documented[part] = set(ticks(r[1]))
    check("preset plugins", documented, modules)


def check_default_config():
    default = conf(PKG / "mycroft.conf")
    count = 0
    for heading in ("Language, units and formats", "Speech engines and audio", "Listener",
                    "Services and access"):
        for r in rows("default-config.md", heading):
            key = ticks(r[0])[0]
            value = default
            for part in key.split("."):
                value = value[part]
            count += 1
            if json.loads(ticks(r[1])[0]) != value:
                problems.append(f"default of {key}: pages {ticks(r[1])[0]}, source {value!r}")
    compared.append(f"{count} default values")

    hotwords = default["hotwords"]
    for r in rows("default-config.md", "Wake words"):
        entry, plugin, fallbacks = ticks(r[1])[0], ticks(r[2])[0], ticks(r[3])
        chain, name = [], hotwords[entry].get("fallback_ww")
        while name:
            chain.append(name)
            name = hotwords[name].get("fallback_ww")
        check(f"wake word {entry}", (plugin, fallbacks), (hotwords[entry]["module"], chain))

    block = text(DOCS / "default-config.md").split("## Intent pipeline", 1)[1]
    block = block.split("```text\n", 1)[1].split("```", 1)[0]
    check("intent pipeline", block.split(), default["intents"]["pipeline"])

    # top-level keys of each json example exist in the default file
    examples = 0
    for page in PAGES:
        for block in re.findall(r"```json\n(.*?)```", text(page), re.S):
            examples += 1
            unknown = [k for k in json.loads(block) if k not in default]
            if unknown:
                problems.append(f"{page.name}: unknown keys in a json example: {unknown}")
    compared.append(f"{examples} json examples")


def check_paths():
    locations = text(PKG / "locations.py") + text(PKG / "meta.py")
    source = set(re.findall(r"environ(?:\.get)?\(\s*['\"](\w+)['\"]", locations))
    documented = {ticks(r[0])[0] for r in rows("config-stack.md", "Environment variables")}
    check("environment variables", sorted(documented), sorted(source))

    layers = rows("config-stack.md", "Layers")
    merge = re.search(r"configs = \[(Configuration\.default.*?)\]", text(PKG / "config.py")).group(1)
    order = [w.strip().removeprefix("Configuration.") for w in merge.split(",")]
    check("layer order", [r[1] for r in layers], order + ["system-wide XDG", "user", "runtime patch"])
    for var, path in re.findall(r"environ\.get\('(OVOS_DISTRIBUTION_CONFIG|MYCROFT_SYSTEM_CONFIG)',\s*f'(/\w+(?:/\w+)?)/",
                                text(PKG / "locations.py")):
        row = next(r for r in layers if var in r[3])
        check(f"path of {var}", ticks(row[2])[0], f"{path}/mycroft/mycroft.conf")


def check_messages():
    source = sorted(set(re.findall(r'bus\.on\("([^"]+)"', text(PKG / "config.py"))))
    documented = sorted(ticks(r[0])[0] for r in rows("python.md", "Bus messages"))
    check("bus messages", documented, source)


def check_deprecated():
    source = set()
    for name in ("config.py", "models.py", "locations.py", "locale.py", "meta.py"):
        top = tree(name).body
        methods = [f for c in top if isinstance(c, ast.ClassDef) and c.name == "Configuration"
                   for f in c.body]
        for node in top + methods:
            if isinstance(node, ast.ClassDef):
                init = next((f for f in node.body
                             if isinstance(f, ast.FunctionDef) and f.name == "__init__"), None)
                if init and "DeprecationWarning" in ast.unparse(init):
                    source.add(node.name)
            elif isinstance(node, ast.FunctionDef):
                body = ast.unparse(node)
                doc = (ast.get_docstring(node) or "").upper()
                # a warning about an argument alone does not deprecate the function
                if ("DeprecationWarning" in body or doc.startswith("DEPRECATED")
                        or "BACKWARDS COMPAT: LOGS WARNING" in doc):
                    source.add(node.name)
    documented = {ticks(r[0])[0] for r in rows("python.md", "Deprecated names")}
    check("deprecated names", sorted(documented), sorted(source))


def check_imports():
    """Each `from ovos_config... import name` in a python block names something real."""
    count = 0
    for page in PAGES:
        for block in re.findall(r"```python\n(.*?)```", text(page), re.S):
            for node in ast.walk(ast.parse(block)):
                if not isinstance(node, ast.ImportFrom) or not node.module.startswith("ovos_config"):
                    continue
                parts = node.module.split(".")[1:]
                module = tree("/".join(parts) + ".py" if parts else "__init__.py")
                names = {n.name for n in module.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
                names |= {a.asname or a.name for n in module.body
                          if isinstance(n, ast.ImportFrom) for a in n.names}
                for alias in node.names:
                    count += 1
                    if alias.name not in names:
                        problems.append(f"{page.name}: {node.module} has no {alias.name}")
    compared.append(f"{count} imports")


def check_project():
    project = tomllib.loads(text(ROOT / "pyproject.toml"))["project"]
    check("install line", re.findall(r"uv pip install --prerelease=allow (\S+)", text(ROOT / "README.md")),
          [project["name"]])
    check("console script", list(project["scripts"]), ["ovos-config"])


for step in (check_project, check_cli, check_languages, check_default_config, check_paths,
             check_messages, check_deprecated, check_imports):
    step()

print("compared: " + ", ".join(compared))
print("not run: the python and bash examples (they need the installed package and a device configuration)")
for problem in problems:
    print(problem)
print(f"differences: {len(problems)}")
sys.exit(1 if problems else 0)
