#!/usr/bin/env python3
"""SBOM reporting for a VI package (.vip) built by VIPM Professional.

After the artifact contract of VITechnologies/SandboxSBOMReporting (BSD-3-Clause):
a built package is a `pkg:vipm` component with the .vip's SHA-256, the spec
that produced it and the source revision; each package it requires is a
`pkg:vipm` component taken from the inventory of the packages VIPM installed
for the LabVIEW version the build used.

    sbom-report.py read-vip <file.vip>
        prints "name", "version" and one "requires" name per line
    sbom-report.py build --vip <file.vip> --inventory <inventory.json>
            [--vipb <path>] [--target <name>] [--revision <sha>] [--repo <url>]
            [--vipm-version <version>] --output <file.cdx.json>
        writes a CycloneDX 1.5 document of the package (exit 1 when a
        required package is not in the inventory)
    sbom-report.py check <file.cdx.json>
        checks a document against the contract and prints one line per rule:
        "ok  " or "FAIL" followed by a space and the rule text; a FAIL line is
        a failed rule

The version condition of a requirement of the spec (`bench_core>=1.0.0`) is
not evaluated: the inventory names the installed version, and the condition's
text is recorded as the component's property `vipm:requirement`.

Exit codes: 0 success, 1 a failed check or input, 2 a usage error.
"""
import argparse
import datetime
import hashlib
import json
import re
import sys
import uuid
import zipfile

SCHEMA = "http://cyclonedx.org/schema/bom-1.5.schema.json"
PURL_PREFIX = "pkg:vipm/"
NAME = re.compile(r"^[A-Za-z0-9_.\-]+$")
SHA256 = re.compile(r"^[0-9a-f]{64}$")
SERIAL = re.compile(r"^urn:uuid:[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")


def read_vip_spec(vip_path):
    """Returns (name, version, requires) from the `spec` entry of a .vip (a zip);
    requires is a list of (package name, requirement text) pairs."""
    with zipfile.ZipFile(vip_path) as archive:
        names = [n for n in archive.namelist() if n == "spec"]
        if len(names) != 1:
            raise ValueError(f"{vip_path}: no single `spec` entry (found {len(names)})")
        text = archive.read("spec").decode("utf-8", "replace")
    values = {}
    for line in text.splitlines():
        match = re.match(r'^([A-Za-z_ ]+)="(.*)"\s*$', line)
        if match and match.group(1) not in values:
            values[match.group(1)] = match.group(2)
    name, version, requires_text = values.get("Name"), values.get("Version"), values.get("Requires", "")
    if not name or not version:
        raise ValueError(f"{vip_path}: the spec has no Name or Version")
    requires = []
    for item in requires_text.split(","):
        match = re.match(r"^\s*([A-Za-z0-9_.\-]+)", item)
        if match:
            requires.append((match.group(1), item.strip()))
    return name, version, requires


def sha256_of(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 16), b""):
            digest.update(block)
    return digest.hexdigest()


def purl_of(name, version):
    return f"{PURL_PREFIX}{name}@{version}"


def build(args):
    name, version, requires = read_vip_spec(args.vip)
    with open(args.inventory, encoding="utf-8-sig") as handle:
        inventory = json.load(handle)
    installed = {}
    for entry in inventory.get("dependencies", []):
        if entry.get("status") == "installed" and entry.get("name"):
            installed[entry["name"]] = entry
    components = []
    missing = []
    for required, requirement_text in requires:
        entry = installed.get(required)
        if entry is None:
            missing.append(required)
            continue
        components.append({
            "type": "library",
            "bom-ref": purl_of(required, entry["installed_version"]),
            "name": required,
            "version": entry["installed_version"],
            "purl": purl_of(required, entry["installed_version"]),
            "properties": [
                {"name": "vipm:display-name", "value": entry.get("display_name", required)},
                {"name": "vipm:component:source", "value": "installed-inventory"},
                {"name": "vipm:requirement", "value": requirement_text},
            ],
        })
    if missing:
        print(f"required packages not in the inventory: {', '.join(missing)}", file=sys.stderr)
        return 1
    root = {
        "type": "library",
        "bom-ref": purl_of(name, version),
        "name": name,
        "version": version,
        "purl": purl_of(name, version),
        "group": "vipm",
        "hashes": [{"alg": "SHA-256", "content": sha256_of(args.vip)}],
        "properties": [{"name": "build:vip", "value": args.vip.replace("\\", "/").rsplit("/", 1)[-1]}],
    }
    for key, prop in (("vipb", "build:vipb"), ("target", "build:target"), ("revision", "build:revision")):
        value = getattr(args, key)
        if value:
            root["properties"].append({"name": prop, "value": value})
    if args.repo and args.revision:
        root["externalReferences"] = [{
            "type": "vcs", "url": args.repo,
            "comment": f"Built from {args.vipb or args.vip} at revision {args.revision}",
        }]
    document = {
        "$schema": SCHEMA,
        "bomFormat": "CycloneDX",
        "specVersion": "1.5",
        "serialNumber": args.serial or f"urn:uuid:{uuid.uuid4()}",
        "version": 1,
        "metadata": {
            "timestamp": args.timestamp or datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
            "component": root,
            "tools": [{"vendor": "JKI", "name": "vipm", "version": args.vipm_version}] if args.vipm_version else [],
        },
        "components": components,
        "dependencies": [{"ref": root["bom-ref"], "dependsOn": [c["bom-ref"] for c in components]}]
        + [{"ref": c["bom-ref"], "dependsOn": []} for c in components],
    }
    with open(args.output, "w", encoding="utf-8", newline="\n") as handle:
        json.dump(document, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    print(f"{name} {version}: {len(components)} required packages, sha256 {root['hashes'][0]['content'][:12]}..., written to {args.output}")
    return 0


def check(path):
    """Checks a document against the contract; returns the number of failed rules."""
    with open(path, encoding="utf-8-sig") as handle:
        doc = json.load(handle)
    failures = []

    def rule(label, ok):
        print(f"{'ok  ' if ok else 'FAIL'} {label}")
        if not ok:
            failures.append(label)

    root = doc.get("metadata", {}).get("component", {})
    components = doc.get("components", [])
    rule("bomFormat is CycloneDX", doc.get("bomFormat") == "CycloneDX")
    rule("specVersion is 1.5", doc.get("specVersion") == "1.5")
    rule("serialNumber is a urn:uuid", bool(SERIAL.match(doc.get("serialNumber", ""))))
    rule("metadata.component has bom-ref, name and version",
         all(root.get(k) for k in ("bom-ref", "name", "version")))
    rule("metadata.component bom-ref is its pkg:vipm purl",
         root.get("bom-ref") == purl_of(root.get("name", ""), root.get("version", "")))
    refs = [c.get("bom-ref") for c in components]
    rule(f"components: each bom-ref is its pkg:vipm purl ({len(components)} components)",
         all(c.get("bom-ref") == c.get("purl") and str(c.get("purl", "")).startswith(PURL_PREFIX) for c in components))
    rule("components: bom-refs are unique", len(set(refs)) == len(refs) and root.get("bom-ref") not in refs)
    hashes = [h for c in [root] + components for h in c.get("hashes", [])]
    rule(f"hashes: {len(hashes)} SHA-256 digests of 64 hex characters",
         all(h.get("alg") == "SHA-256" and SHA256.match(h.get("content", "")) for h in hashes))
    known = {root.get("bom-ref")} | set(refs)
    graph = doc.get("dependencies", [])
    node_refs = [node.get("ref") for node in graph]
    edge_refs = [edge for node in graph for edge in node.get("dependsOn", [])]
    rule(f"dependencies: every ref and dependsOn entry is a bom-ref of the document ({len(graph)} nodes, {len(edge_refs)} edges)",
         all(r in known for r in node_refs + edge_refs))
    rule("dependencies: node refs are unique", len(set(node_refs)) == len(node_refs))
    rule("dependencies: the root and every component have a node", set(node_refs) == known)
    root_edges = next((set(node.get("dependsOn", [])) for node in graph if node.get("ref") == root.get("bom-ref")), set())
    rule("dependencies: the root reaches every component and only the components",
         root_edges == set(refs))
    return len(failures)


def main(argv):
    parser = argparse.ArgumentParser(prog="sbom-report.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    read = commands.add_parser("read-vip")
    read.add_argument("vip")
    make = commands.add_parser("build")
    make.add_argument("--vip", required=True)
    make.add_argument("--inventory", required=True)
    make.add_argument("--vipb")
    make.add_argument("--target")
    make.add_argument("--revision")
    make.add_argument("--repo")
    make.add_argument("--vipm-version")
    make.add_argument("--serial")
    make.add_argument("--timestamp")
    make.add_argument("--output", required=True)
    verify = commands.add_parser("check")
    verify.add_argument("path")
    args = parser.parse_args(argv)
    try:
        if args.command == "read-vip":
            name, version, requires = read_vip_spec(args.vip)
            print(f"name={name}\nversion={version}")
            for item, _ in requires:
                print(f"requires={item}")
            return 0
        if args.command == "build":
            return build(args)
        return 1 if check(args.path) else 0
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as error:
        print(f"{args.command}: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
