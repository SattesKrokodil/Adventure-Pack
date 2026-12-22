#!/usr/bin/env python3
"""
Independent QA Verification Audit for AdventurePack v2.0.2 Royal Codex Wiki.
Audits wiki/dist/, wiki/astro.config.mjs, wiki/src/data/manifest.json,
wiki/.github/workflows/deploy.yml, and git-tracked size under wiki/.
Exit code 0 = all checks passed with 0 errors.
"""

from __future__ import annotations

import json
import os
import re
import sys
from collections import defaultdict
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlsplit

try:
    import yaml
except ImportError:
    yaml = None

WIKI_DIR = Path(__file__).resolve().parent.parent
DIST_DIR = WIKI_DIR / "dist"
ASTRO_CONFIG = WIKI_DIR / "astro.config.mjs"
MANIFEST_PATH = WIKI_DIR / "src" / "data" / "manifest.json"
WORKFLOW_PATH = WIKI_DIR / ".github" / "workflows" / "deploy.yml"
PACKAGE_JSON_PATH = WIKI_DIR / "package.json"
PACKAGE_LOCK_PATH = WIKI_DIR / "package-lock.json"
GITIGNORE_PATH = WIKI_DIR / ".gitignore"

EXPECTED_BASE = "/Adventure-Pack"
EXPECTED_CONTENT_PAGES = 29
EXPECTED_TOTAL_HTML = 30  # 29 content pages + 404.html

# All 26 required manifest counts that must be backed by CodexDatabase instances
REQUIRED_MANIFEST_DATASETS: dict[str, tuple[int, str]] = {
    "quests": (380, "quests/codex/index.html"),
    "karsheimNpcs": (31, "karsheim/npcs-and-merchants/index.html"),
    "karsheimOffers": (260, "karsheim/npcs-and-merchants/index.html"),
    "karsheimSanctums": (8, "karsheim/hall-of-realms/index.html"),
    "skillNodes": (997, "combat/skill-trees/index.html"),
    "runes": (26, "magic/spellforge-and-runes/index.html"),
    "baseCantrips": (26, "magic/spellforge-and-runes/index.html"),
    "archetypes": (110, "magic/spells-and-gems/index.html"),
    "elementalCombos": (55, "magic/spellforge-and-runes/index.html"),
    "supportGems": (16, "magic/spells-and-gems/index.html"),
    "mobDropSpells": (24, "magic/spells-and-gems/index.html"),
    "gearSets": (52, "gear/tiers-and-sets/index.html"),
    "uniques": (232, "gear/uniques-and-mob-armor/index.html"),
    "runewords": (69, "gear/affixes-sockets-runewords/index.html"),
    "socketEffects": (141, "gear/affixes-sockets-runewords/index.html"),
    "affixes": (311, "gear/affixes-sockets-runewords/index.html"),
    "dungeons": (20, "dungeons/biome-dungeons/index.html"),
    "trials": (20, "dungeons/jumping-puzzles/index.html"),
    "wyrdBiomes": (15, "realms/the-wyrd/index.html"),
    "dimensions": (23, "realms/world-and-seasons/index.html"),
    "supplyWebLinks": (33, "professions/overview-and-supply-web/index.html"),
    "blueprints": (60, "professions/discoverable-blueprints/index.html"),
    "mounts": (17, "companions/mounts/index.html"),
    "familiars": (15, "companions/familiars/index.html"),
    "cards": (361, "companions/cards-backpacks-titles/index.html"),
    "titles": (74, "companions/cards-backpacks-titles/index.html"),
}

BAD_TEXT_PATTERNS = [
    ("object_object", re.compile(r"\[object Object\]", re.IGNORECASE)),
    ("undefined_token", re.compile(r"\bundefined\b")),
    ("nan_token", re.compile(r"\bNaN\b")),
]


class PageHTMLAuditor(HTMLParser):
    """Extracts links, assets, JSON script payloads, and visible text from an HTML page."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.a_hrefs: list[tuple[int, str, dict[str, str]]] = []
        self.img_srcs: list[tuple[int, str, dict[str, str]]] = []
        self.link_hrefs: list[tuple[int, str, dict[str, str]]] = []
        self.script_srcs: list[tuple[int, str, dict[str, str]]] = []
        self.codex_payloads: list[tuple[int, str]] = []
        self.gallery_payloads: list[tuple[int, str]] = []
        self.visible_text_chunks: list[tuple[int, str]] = []
        self.element_ids: set[str] = set()

        self._in_script = False
        self._in_style = False
        self._capture_script_kind: str | None = None
        self._capture_start_line = 0
        self._script_buf: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag_l = tag.lower()
        attr_map = {k.lower(): (v if v is not None else "") for k, v in attrs}
        line = self.getpos()[0]

        if attr_map.get("id"):
            self.element_ids.add(attr_map["id"])

        if tag_l == "a" and "href" in attr_map:
            self.a_hrefs.append((line, attr_map["href"], attr_map))
        elif tag_l == "img" and "src" in attr_map:
            self.img_srcs.append((line, attr_map["src"], attr_map))
        elif tag_l == "link" and "href" in attr_map:
            self.link_hrefs.append((line, attr_map["href"], attr_map))
        elif tag_l == "script":
            self._in_script = True
            if "src" in attr_map:
                self.script_srcs.append((line, attr_map["src"], attr_map))
            if attr_map.get("type", "").lower() == "application/json":
                if "data-codex-payload" in attr_map:
                    self._capture_script_kind = "codex"
                    self._capture_start_line = line
                    self._script_buf = []
                elif "data-gallery-data" in attr_map:
                    self._capture_script_kind = "gallery"
                    self._capture_start_line = line
                    self._script_buf = []
        elif tag_l == "style":
            self._in_style = True

    def handle_endtag(self, tag: str) -> None:
        tag_l = tag.lower()
        if tag_l == "script":
            if self._capture_script_kind == "codex":
                self.codex_payloads.append((self._capture_start_line, "".join(self._script_buf)))
            elif self._capture_script_kind == "gallery":
                self.gallery_payloads.append((self._capture_start_line, "".join(self._script_buf)))
            self._in_script = False
            self._capture_script_kind = None
            self._script_buf = []
        elif tag_l == "style":
            self._in_style = False

    def handle_data(self, data: str) -> None:
        if self._in_script:
            if self._capture_script_kind is not None:
                self._script_buf.append(data)
            return
        if self._in_style:
            return
        if data.strip():
            self.visible_text_chunks.append((self.getpos()[0], data))


def get_field(obj: dict[str, Any], key: str) -> Any:
    if not isinstance(obj, dict) or not key:
        return None
    if key in obj:
        return obj[key]
    acc: Any = obj
    for part in key.split("."):
        if isinstance(acc, dict) and part in acc:
            acc = acc[part]
        else:
            return None
    return acc


def resolve_asset_js_equiv(base_url: str, raw_path: Any) -> str:
    if not isinstance(raw_path, str) or not raw_path.strip():
        return ""
    if re.match(r"^(https?:|data:|//)", raw_path, re.IGNORECASE):
        return raw_path
    cleaned = raw_path.strip().lstrip("/")
    base_no_lead = base_url.lstrip("/")
    if base_no_lead and cleaned.startswith(base_no_lead):
        return "/" + cleaned
    return base_url + cleaned


def map_internal_path_to_dist(url_path: str, *, allow_dir_index: bool) -> Path | None:
    """Resolve an internal /Adventure-Pack/... URL path to an existing file in DIST_DIR."""
    parsed = urlsplit(url_path)
    path = unquote(parsed.path)

    if path == EXPECTED_BASE or path == f"{EXPECTED_BASE}/":
        candidate = DIST_DIR / "index.html"
        return candidate if candidate.is_file() else None

    prefix = f"{EXPECTED_BASE}/"
    if not path.startswith(prefix):
        return None

    rel = path[len(prefix) :].lstrip("/")
    if not rel:
        candidate = DIST_DIR / "index.html"
        return candidate if candidate.is_file() else None

    target = DIST_DIR / rel
    if target.is_file():
        return target
    if allow_dir_index:
        idx = target / "index.html"
        if idx.is_file():
            return idx
        # Also allow .html extensionless if Astro emitted foo.html
        html_file = DIST_DIR / f"{rel.rstrip('/')}.html"
        if html_file.is_file():
            return html_file
    return None


def is_external_or_special(url: str) -> bool:
    u = url.strip()
    if not u or u.startswith("#") or u.startswith("//"):
        return True
    lower = u.lower()
    return lower.startswith(("http://", "https://", "mailto:", "tel:", "data:", "javascript:"))


def parse_astro_sidebar_links(config_text: str) -> tuple[str | None, list[tuple[str, str]]]:
    base_match = re.search(r"base\s*:\s*['\"]([^'\"]+)['\"]", config_text)
    base = base_match.group(1) if base_match else None
    links = re.findall(
        r"\{\s*label\s*:\s*['\"]([^'\"]+)['\"]\s*,\s*link\s*:\s*['\"]([^'\"]+)['\"]\s*\}",
        config_text,
    )
    return base, links


def check_text_defects(text: str) -> list[tuple[str, str]]:
    hits: list[tuple[str, str]] = []
    for name, pat in BAD_TEXT_PATTERNS:
        m = pat.search(text)
        if m:
            start = max(0, m.start() - 40)
            end = min(len(text), m.end() + 40)
            snippet = text[start:end].replace("\n", " ").strip()
            hits.append((name, snippet))
    return hits


def recursive_strings(val: Any, path_prefix: str = "") -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    if isinstance(val, str):
        out.append((path_prefix, val))
    elif isinstance(val, list):
        for i, item in enumerate(val):
            out.extend(recursive_strings(item, f"{path_prefix}[{i}]"))
    elif isinstance(val, dict):
        for k, v in val.items():
            sub = f"{path_prefix}.{k}" if path_prefix else str(k)
            out.extend(recursive_strings(v, sub))
    return out


def main() -> int:
    errors: list[str] = []
    warnings: list[str] = []

    if not DIST_DIR.is_dir():
        print(f"FATAL: {DIST_DIR} does not exist. Run `npm run build` in wiki/ first.")
        return 1

    # -------------------------------------------------------------------------
    # 1. HTML PAGE COUNT & SIDEBAR COVERAGE
    # -------------------------------------------------------------------------
    config_text = ASTRO_CONFIG.read_text(encoding="utf-8")
    configured_base, sidebar_links = parse_astro_sidebar_links(config_text)
    if configured_base != EXPECTED_BASE:
        errors.append(
            f"[CONFIG] astro.config.mjs base is {configured_base!r}, expected {EXPECTED_BASE!r}"
        )

    html_files = sorted(DIST_DIR.rglob("*.html"))
    rel_html_set = {p.relative_to(DIST_DIR).as_posix() for p in html_files}

    if len(html_files) != EXPECTED_TOTAL_HTML:
        errors.append(
            f"[PAGES] Expected {EXPECTED_TOTAL_HTML} HTML files ({EXPECTED_CONTENT_PAGES} content + 404.html), found {len(html_files)}"
        )

    if "404.html" not in rel_html_set:
        errors.append("[PAGES] Missing dist/404.html")
    if "index.html" not in rel_html_set:
        errors.append("[PAGES] Missing dist/index.html (homepage)")

    expected_content_html = {"index.html"}
    for label, link in sidebar_links:
        slug = link.strip("/")
        expected_rel = f"{slug}/index.html" if slug else "index.html"
        expected_content_html.add(expected_rel)
        if expected_rel not in rel_html_set:
            errors.append(
                f"[SIDEBAR] Sidebar entry {label!r} ({link}) missing built page dist/{expected_rel}"
            )

    actual_content_html = rel_html_set - {"404.html"}
    if len(actual_content_html) != EXPECTED_CONTENT_PAGES:
        errors.append(
            f"[PAGES] Expected {EXPECTED_CONTENT_PAGES} content HTML pages, found {len(actual_content_html)}"
        )
    extra_pages = actual_content_html - expected_content_html
    missing_pages = expected_content_html - actual_content_html
    if extra_pages:
        errors.append(f"[PAGES] Built HTML pages not in sidebar/home: {sorted(extra_pages)}")
    if missing_pages:
        errors.append(f"[PAGES] Sidebar/home pages missing from dist: {sorted(missing_pages)}")

    # -------------------------------------------------------------------------
    # 2. AUDIT ALL HTML FILES: LINKS, IMAGES, ASSETS, DOUBLE-BASE, TEXT, PAYLOADS
    # -------------------------------------------------------------------------
    double_base_re = re.compile(r"/Adventure-Pack/Adventure-Pack(?:/|\b)")

    total_a_tags = 0
    total_img_tags = 0
    total_link_tags = 0
    total_script_tags = 0
    total_gallery_imgs = 0
    broken_links = 0
    unprefixed_links = 0
    double_base_hits = 0
    broken_assets = 0
    text_defect_hits = 0

    codex_instances: list[dict[str, Any]] = []
    codex_id_map: dict[str, str] = {}
    codex_icon_refs_checked = 0
    codex_icon_missing = 0
    codex_cell_defects = 0
    page_ids: dict[str, set[str]] = {}
    fragment_checks: list[tuple[str, int, str]] = []

    for html_path in html_files:
        rel_page = html_path.relative_to(DIST_DIR).as_posix()
        raw_html = html_path.read_text(encoding="utf-8")

        # Raw double-base sweep across entire HTML document
        for m in double_base_re.finditer(raw_html):
            double_base_hits += 1
            snippet = raw_html[max(0, m.start() - 30) : min(len(raw_html), m.end() + 40)].replace("\n", " ")
            errors.append(f"[DOUBLE-BASE] dist/{rel_page}: {snippet!r}")

        parser = PageHTMLAuditor()
        parser.feed(raw_html)
        parser.close()
        page_ids[rel_page] = parser.element_ids

        # Audit <a href>
        for line, href, _attrs in parser.a_hrefs:
            total_a_tags += 1
            u = href.strip()
            if u.startswith("#") and len(u) > 1:
                fragment_checks.append((rel_page, line, u))
            elif u.startswith(f"{EXPECTED_BASE}/") and "#" in u:
                fragment_checks.append((rel_page, line, u))
            if not u or is_external_or_special(u):
                continue
            if double_base_re.search(u):
                double_base_hits += 1
                errors.append(f"[A-DOUBLE-BASE] dist/{rel_page}:{line} href={u!r}")
                continue
            if u.startswith("/"):
                if not (u == EXPECTED_BASE or u.startswith(f"{EXPECTED_BASE}/")):
                    unprefixed_links += 1
                    errors.append(f"[A-UNPREFIXED] dist/{rel_page}:{line} href={u!r}")
                    continue
                if map_internal_path_to_dist(u, allow_dir_index=True) is None:
                    broken_links += 1
                    errors.append(f"[A-BROKEN] dist/{rel_page}:{line} href={u!r}")
            else:
                # Relative link
                rel_clean = unquote(urlsplit(u).path)
                if rel_clean:
                    cand = (html_path.parent / rel_clean).resolve()
                    if not (cand.is_file() or (cand / "index.html").is_file()):
                        broken_links += 1
                        errors.append(f"[A-BROKEN-REL] dist/{rel_page}:{line} href={u!r}")

        # Audit <img src>
        for line, src, attrs in parser.img_srcs:
            total_img_tags += 1
            u = src.strip()
            if not u:
                if "data-gallery-img" in attrs:
                    continue
                broken_assets += 1
                errors.append(f"[IMG-EMPTY] dist/{rel_page}:{line} empty <img src>")
                continue
            if is_external_or_special(u):
                continue
            if double_base_re.search(u):
                double_base_hits += 1
                errors.append(f"[IMG-DOUBLE-BASE] dist/{rel_page}:{line} src={u!r}")
                continue
            if u.startswith("/"):
                if not u.startswith(f"{EXPECTED_BASE}/"):
                    unprefixed_links += 1
                    errors.append(f"[IMG-UNPREFIXED] dist/{rel_page}:{line} src={u!r}")
                    continue
                if map_internal_path_to_dist(u, allow_dir_index=False) is None:
                    broken_assets += 1
                    errors.append(f"[IMG-BROKEN] dist/{rel_page}:{line} src={u!r}")
            else:
                rel_clean = unquote(urlsplit(u).path)
                cand = (html_path.parent / rel_clean).resolve()
                if not cand.is_file():
                    broken_assets += 1
                    errors.append(f"[IMG-BROKEN-REL] dist/{rel_page}:{line} src={u!r}")

        # Audit <link href>
        for line, href, attrs in parser.link_hrefs:
            total_link_tags += 1
            u = href.strip()
            if not u or is_external_or_special(u):
                continue
            if double_base_re.search(u):
                double_base_hits += 1
                errors.append(f"[LINK-DOUBLE-BASE] dist/{rel_page}:{line} href={u!r}")
                continue
            if u.startswith("/"):
                if not (u == EXPECTED_BASE or u.startswith(f"{EXPECTED_BASE}/")):
                    unprefixed_links += 1
                    errors.append(f"[LINK-UNPREFIXED] dist/{rel_page}:{line} href={u!r}")
                    continue
                if map_internal_path_to_dist(u, allow_dir_index=False) is None:
                    broken_assets += 1
                    errors.append(f"[LINK-BROKEN] dist/{rel_page}:{line} href={u!r}")

        # Audit <script src>
        for line, src, _attrs in parser.script_srcs:
            total_script_tags += 1
            u = src.strip()
            if not u or is_external_or_special(u):
                continue
            if double_base_re.search(u):
                double_base_hits += 1
                errors.append(f"[SCRIPT-DOUBLE-BASE] dist/{rel_page}:{line} src={u!r}")
                continue
            if u.startswith("/"):
                if not u.startswith(f"{EXPECTED_BASE}/"):
                    unprefixed_links += 1
                    errors.append(f"[SCRIPT-UNPREFIXED] dist/{rel_page}:{line} src={u!r}")
                    continue
                if map_internal_path_to_dist(u, allow_dir_index=False) is None:
                    broken_assets += 1
                    errors.append(f"[SCRIPT-BROKEN] dist/{rel_page}:{line} src={u!r}")

        # Audit ShowcaseGallery JSON payloads
        for line, raw_json in parser.gallery_payloads:
            try:
                g_items = json.loads(raw_json)
            except json.JSONDecodeError as exc:
                errors.append(f"[GALLERY-JSON] dist/{rel_page}:{line} invalid JSON: {exc}")
                continue
            for idx, entry in enumerate(g_items):
                total_gallery_imgs += 1
                g_src = str(entry.get("src", "")).strip()
                if not g_src.startswith(f"{EXPECTED_BASE}/"):
                    unprefixed_links += 1
                    errors.append(f"[GALLERY-UNPREFIXED] dist/{rel_page}:{line} item[{idx}] src={g_src!r}")
                elif double_base_re.search(g_src):
                    double_base_hits += 1
                    errors.append(f"[GALLERY-DOUBLE-BASE] dist/{rel_page}:{line} item[{idx}] src={g_src!r}")
                elif map_internal_path_to_dist(g_src, allow_dir_index=False) is None:
                    broken_assets += 1
                    errors.append(f"[GALLERY-BROKEN] dist/{rel_page}:{line} item[{idx}] src={g_src!r}")

        # Audit rendered visible text for [object Object], undefined, NaN
        for line, chunk in parser.visible_text_chunks:
            for defect_kind, snippet in check_text_defects(chunk):
                text_defect_hits += 1
                errors.append(f"[TEXT-{defect_kind}] dist/{rel_page}:{line} -> {snippet!r}")

        # Audit embedded CodexDatabase JSON payloads
        for line, raw_json in parser.codex_payloads:
            try:
                payload = json.loads(raw_json)
            except json.JSONDecodeError as exc:
                errors.append(f"[CODEX-JSON] dist/{rel_page}:{line} invalid JSON: {exc}")
                continue

            cid = payload.get("id", "")
            base_url = payload.get("baseUrl", "")
            columns = payload.get("columns", [])
            filters = payload.get("filters", [])
            detail_keys = payload.get("detailKeys", [])
            items = payload.get("items", [])

            if not cid:
                errors.append(f"[CODEX-ID] dist/{rel_page}:{line} missing CodexDatabase id")
            elif cid in codex_id_map:
                errors.append(
                    f"[CODEX-DUP-ID] Duplicate CodexDatabase id {cid!r} in dist/{rel_page} and dist/{codex_id_map[cid]}"
                )
            else:
                codex_id_map[cid] = rel_page

            if base_url != f"{EXPECTED_BASE}/":
                errors.append(
                    f"[CODEX-BASE] dist/{rel_page} ({cid}) baseUrl={base_url!r}, expected {EXPECTED_BASE + '/'!r}"
                )

            if not isinstance(items, list) or len(items) == 0:
                errors.append(f"[CODEX-EMPTY] dist/{rel_page} ({cid}) has empty items array")
                continue

            codex_instances.append(
                {
                    "id": cid,
                    "page": rel_page,
                    "count": len(items),
                    "columns": len(columns),
                    "filters": len(filters),
                    "detailKeys": len(detail_keys),
                }
            )

            # Track whether every column/filter/detail key actually resolves to data on at least one row
            col_non_null = {c["key"]: 0 for c in columns if "key" in c}
            flt_non_null = {f["key"]: 0 for f in filters if "key" in f}
            dtl_non_null = {d["key"]: 0 for d in detail_keys if "key" in d}

            icon_col_keys = {c["key"] for c in columns if c.get("type") == "icon" and "key" in c}
            icon_col_keys.add("icon")  # Always audit any `icon` field on every item

            for row_idx, item in enumerate(items):
                if not isinstance(item, dict):
                    codex_cell_defects += 1
                    errors.append(f"[CODEX-ROW] {cid} row[{row_idx}] is not an object")
                    continue

                # Check all icon paths
                for ik in icon_col_keys:
                    raw_icon = get_field(item, ik)
                    if isinstance(raw_icon, str) and raw_icon.strip():
                        codex_icon_refs_checked += 1
                        resolved = resolve_asset_js_equiv(base_url, raw_icon)
                        if double_base_re.search(resolved):
                            codex_icon_missing += 1
                            errors.append(
                                f"[CODEX-ICON-DOUBLE-BASE] {cid} row[{row_idx}] {ik}={raw_icon!r} -> {resolved!r}"
                            )
                        elif not resolved.startswith(f"{EXPECTED_BASE}/"):
                            codex_icon_missing += 1
                            errors.append(
                                f"[CODEX-ICON-UNPREFIXED] {cid} row[{row_idx}] {ik}={raw_icon!r} -> {resolved!r}"
                            )
                        elif map_internal_path_to_dist(resolved, allow_dir_index=False) is None:
                            codex_icon_missing += 1
                            errors.append(
                                f"[CODEX-ICON-MISSING] {cid} row[{row_idx}] ({item.get('id') or item.get('name') or item.get('displayName')}) {ik}={raw_icon!r} -> {resolved!r}"
                            )

                # Audit columns (including simulating String(raw) for non-list/icon types!)
                for col in columns:
                    ckey = col.get("key", "")
                    ctype = col.get("type", "text")
                    val = get_field(item, ckey)
                    if val is not None and val != "" and val != []:
                        col_non_null[ckey] = col_non_null.get(ckey, 0) + 1

                    if ctype == "icon":
                        continue
                    if ctype == "list":
                        arr = val if isinstance(val, list) else ([val] if val is not None and str(val).strip() != "" else [])
                        for elem_i, elem in enumerate(arr):
                            if isinstance(elem, (dict, list)):
                                codex_cell_defects += 1
                                errors.append(
                                    f"[CODEX-CELL-OBJ] {cid} row[{row_idx}] list col {ckey}[{elem_i}] contains {type(elem).__name__} (renders as [object Object])"
                                )
                            else:
                                for d_kind, snip in check_text_defects(str(elem)):
                                    codex_cell_defects += 1
                                    errors.append(
                                        f"[CODEX-CELL-{d_kind}] {cid} row[{row_idx}] col {ckey}: {snip!r}"
                                    )
                    elif ctype == "badge":
                        arr = val if isinstance(val, list) else ([val] if val is not None and str(val).strip() != "" else [])
                        for elem_i, elem in enumerate(arr):
                            if isinstance(elem, (dict, list)):
                                codex_cell_defects += 1
                                errors.append(
                                    f"[CODEX-CELL-OBJ] {cid} row[{row_idx}] badge col {ckey}[{elem_i}] contains {type(elem).__name__}"
                                )
                            else:
                                for d_kind, snip in check_text_defects(str(elem)):
                                    codex_cell_defects += 1
                                    errors.append(
                                        f"[CODEX-CELL-{d_kind}] {cid} row[{row_idx}] col {ckey}: {snip!r}"
                                    )
                    else:
                        if isinstance(val, dict):
                            codex_cell_defects += 1
                            errors.append(
                                f"[CODEX-CELL-OBJ] {cid} row[{row_idx}] col {ckey} (type={ctype}) is a dict -> renders as [object Object]"
                            )
                        elif isinstance(val, list):
                            # JS String([obj]) renders "[object Object]"
                            if any(isinstance(x, dict) for x in val):
                                codex_cell_defects += 1
                                errors.append(
                                    f"[CODEX-CELL-OBJ] {cid} row[{row_idx}] col {ckey} (type={ctype}) is list of dicts -> renders as [object Object]"
                                )
                        elif val is not None:
                            for d_kind, snip in check_text_defects(str(val)):
                                codex_cell_defects += 1
                                errors.append(
                                    f"[CODEX-CELL-{d_kind}] {cid} row[{row_idx}] col {ckey}: {snip!r}"
                                )

                # Audit filter values
                for flt in filters:
                    fkey = flt.get("key", "")
                    val = get_field(item, fkey)
                    if val is not None and val != "" and val != []:
                        flt_non_null[fkey] = flt_non_null.get(fkey, 0) + 1

                # Audit detailKeys recursively
                for dk in detail_keys:
                    dkey = dk.get("key", "")
                    val = get_field(item, dkey)
                    if val is not None and val != "" and val != [] and val != {}:
                        dtl_non_null[dkey] = dtl_non_null.get(dkey, 0) + 1
                    for sub_path, s_val in recursive_strings(val, dkey):
                        for d_kind, snip in check_text_defects(s_val):
                            codex_cell_defects += 1
                            errors.append(
                                f"[CODEX-DETAIL-{d_kind}] {cid} row[{row_idx}] {sub_path}: {snip!r}"
                            )

            # Verify no column / filter / detailKey is completely empty across ALL rows (catches field typos)
            for k, cnt in col_non_null.items():
                if cnt == 0:
                    errors.append(f"[CODEX-EMPTY-COL] {cid} ({rel_page}) column key {k!r} is empty on ALL {len(items)} rows")
            for k, cnt in flt_non_null.items():
                if cnt == 0:
                    errors.append(f"[CODEX-EMPTY-FILTER] {cid} ({rel_page}) filter key {k!r} is empty on ALL {len(items)} rows")
            for k, cnt in dtl_non_null.items():
                if cnt == 0:
                    warnings.append(f"[CODEX-EMPTY-DETAIL] {cid} ({rel_page}) detail key {k!r} is empty on ALL {len(items)} rows")

    # Verify internal fragment anchors (#id) across all pages
    broken_fragments = 0
    for src_page, line, href in fragment_checks:
        if href.startswith("#"):
            frag = unquote(href[1:])
            if frag and frag not in page_ids.get(src_page, set()):
                broken_fragments += 1
                errors.append(f"[ANCHOR-BROKEN] dist/{src_page}:{line} href={href!r} target id not found")
        else:
            path_part, frag = href.split("#", 1)
            frag = unquote(frag)
            if not frag:
                continue
            target_file = map_internal_path_to_dist(path_part, allow_dir_index=True)
            if target_file is not None:
                target_rel = target_file.relative_to(DIST_DIR).as_posix()
                if frag not in page_ids.get(target_rel, set()):
                    broken_fragments += 1
                    errors.append(
                        f"[ANCHOR-BROKEN] dist/{src_page}:{line} href={href!r} id #{frag} not in dist/{target_rel}"
                    )

    # Verify sitemap files & built CSS url() references
    sitemap_urls = 0
    sitemap_index = DIST_DIR / "sitemap-index.xml"
    sitemap_0 = DIST_DIR / "sitemap-0.xml"
    if not sitemap_index.is_file() or not sitemap_0.is_file():
        errors.append("[SITEMAP] Missing sitemap-index.xml or sitemap-0.xml in dist/")
    else:
        sm_txt = sitemap_0.read_text(encoding="utf-8")
        if double_base_re.search(sm_txt):
            errors.append("[SITEMAP] Double base prefix found in sitemap-0.xml")
        sitemap_urls = len(re.findall(r"<loc>", sm_txt))
        if sitemap_urls != EXPECTED_CONTENT_PAGES:
            errors.append(f"[SITEMAP] sitemap-0.xml has {sitemap_urls} URLs, expected {EXPECTED_CONTENT_PAGES}")

    css_url_re = re.compile(r"url\(\s*['\"]?([^)'\"]+)['\"]?\s*\)")
    for css_path in sorted(DIST_DIR.rglob("*.css")):
        css_rel = css_path.relative_to(DIST_DIR).as_posix()
        css_txt = css_path.read_text(encoding="utf-8")
        for m in css_url_re.finditer(css_txt):
            cu = m.group(1).strip()
            if not cu or is_external_or_special(cu):
                continue
            if double_base_re.search(cu):
                double_base_hits += 1
                errors.append(f"[CSS-DOUBLE-BASE] dist/{css_rel} url({cu})")
            elif cu.startswith("/"):
                if not cu.startswith(f"{EXPECTED_BASE}/"):
                    unprefixed_links += 1
                    errors.append(f"[CSS-UNPREFIXED] dist/{css_rel} url({cu})")
                elif map_internal_path_to_dist(cu, allow_dir_index=False) is None:
                    broken_assets += 1
                    errors.append(f"[CSS-BROKEN] dist/{css_rel} url({cu})")

    # -------------------------------------------------------------------------
    # 3. VERIFY MANIFEST COUNTS AGAINST CODEXDATABASE INSTANCES
    # -------------------------------------------------------------------------
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    m_counts: dict[str, int] = manifest.get("counts", {})

    if len(codex_instances) < 21:
        errors.append(f"[CODEX-COUNT] Expected >= 21 CodexDatabase instances, found {len(codex_instances)}")

    # Group CodexDatabase instances by page so we can match each required dataset on its exact page & count
    by_page: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for inst in codex_instances:
        by_page[inst["page"]].append(inst)

    matched_manifest_datasets: dict[str, str] = {}
    used_instance_ids: set[str] = set()

    for m_key, (expected_num, expected_page) in REQUIRED_MANIFEST_DATASETS.items():
        actual_manifest = m_counts.get(m_key)
        if actual_manifest != expected_num:
            errors.append(
                f"[MANIFEST] manifest.json counts.{m_key}={actual_manifest}, expected {expected_num}"
            )
            continue

        candidates = [
            inst
            for inst in by_page.get(expected_page, [])
            if inst["count"] == actual_manifest and inst["id"] not in used_instance_ids
        ]
        if not candidates:
            page_summary = [(i["id"], i["count"]) for i in by_page.get(expected_page, [])]
            errors.append(
                f"[CODEX-MANIFEST-MISMATCH] Dataset {m_key} (expected count {actual_manifest} on {expected_page}) not matched! Page tables: {page_summary}"
            )
        else:
            chosen = candidates[0]
            used_instance_ids.add(chosen["id"])
            matched_manifest_datasets[m_key] = f"{chosen['id']} ({chosen['count']})"

    # Verify Mob Bestiary dataset (mobs >= 450 & mob-bestiary-db exact match on realms/mob-drops/index.html)
    mobs_manifest_count = m_counts.get("mobs", 0)
    if not isinstance(mobs_manifest_count, int) or mobs_manifest_count < 450:
        errors.append(
            f"[MANIFEST] manifest.json counts.mobs={mobs_manifest_count}, expected >= 450"
        )
    else:
        mob_tables = [
            inst
            for inst in by_page.get("realms/mob-drops/index.html", [])
            if inst["id"] == "mob-bestiary-db" and inst["count"] == mobs_manifest_count
        ]
        if not mob_tables:
            page_summary = [(i["id"], i["count"]) for i in by_page.get("realms/mob-drops/index.html", [])]
            errors.append(
                f"[CODEX-MANIFEST-MISMATCH] Dataset mobs (expected mob-bestiary-db with {mobs_manifest_count} rows on realms/mob-drops/index.html) not matched! Page tables: {page_summary}"
            )
        else:
            matched_manifest_datasets["mobs"] = f"mob-bestiary-db ({mobs_manifest_count})"

    # -------------------------------------------------------------------------
    # 4. VERIFY PAGEFIND SEARCH INDEX
    # -------------------------------------------------------------------------
    pf_dir = DIST_DIR / "pagefind"
    pf_js = pf_dir / "pagefind.js"
    pf_entry = pf_dir / "pagefind-entry.json"
    pf_fragments = sorted((pf_dir / "fragment").glob("*.pf_fragment")) if (pf_dir / "fragment").is_dir() else []
    pf_indices = sorted((pf_dir / "index").glob("*.pf_index")) if (pf_dir / "index").is_dir() else []
    pf_page_count = 0

    if not pf_dir.is_dir():
        errors.append("[PAGEFIND] dist/pagefind/ directory missing")
    else:
        if not pf_js.is_file() or pf_js.stat().st_size == 0:
            errors.append("[PAGEFIND] dist/pagefind/pagefind.js missing or empty")
        if not pf_entry.is_file():
            errors.append("[PAGEFIND] dist/pagefind/pagefind-entry.json missing")
        else:
            try:
                entry_data = json.loads(pf_entry.read_text(encoding="utf-8"))
                pf_page_count = sum(
                    int(lang.get("page_count", 0))
                    for lang in entry_data.get("languages", {}).values()
                )
                if pf_page_count != EXPECTED_CONTENT_PAGES:
                    errors.append(
                        f"[PAGEFIND] pagefind-entry.json reports page_count={pf_page_count}, expected {EXPECTED_CONTENT_PAGES}"
                    )
            except Exception as exc:
                errors.append(f"[PAGEFIND] Failed to parse pagefind-entry.json: {exc}")
        if len(pf_fragments) < EXPECTED_CONTENT_PAGES:
            errors.append(
                f"[PAGEFIND] Expected >= {EXPECTED_CONTENT_PAGES} .pf_fragment files, found {len(pf_fragments)}"
            )
        if len(pf_indices) == 0:
            errors.append("[PAGEFIND] No .pf_index files found in dist/pagefind/index/")

    # -------------------------------------------------------------------------
    # 5. VERIFY GITHUB ACTIONS WORKFLOW (.github/workflows/deploy.yml)
    # -------------------------------------------------------------------------
    if not WORKFLOW_PATH.is_file():
        errors.append("[WORKFLOW] Missing wiki/.github/workflows/deploy.yml")
    elif yaml is None:
        errors.append("[WORKFLOW] PyYAML not installed; cannot validate deploy.yml")
    else:
        try:
            wf = yaml.safe_load(WORKFLOW_PATH.read_text(encoding="utf-8"))
            if not isinstance(wf, dict):
                errors.append("[WORKFLOW] deploy.yml did not parse into a YAML mapping")
            else:
                # PyYAML YAML 1.1 loads `on:` as boolean True
                on_block = wf.get("on", wf.get(True))
                branches = []
                if isinstance(on_block, dict):
                    push_block = on_block.get("push", {})
                    if isinstance(push_block, dict):
                        branches = push_block.get("branches", []) or []
                if "master" not in branches:
                    errors.append(f"[WORKFLOW] deploy.yml on.push.branches={branches!r}, missing 'master'")

                jobs = wf.get("jobs", {})
                build_job = jobs.get("build", {})
                deploy_job = jobs.get("deploy", {})
                steps = build_job.get("steps", [])

                node_ver = None
                has_npm_ci = False
                has_npm_build = False
                upload_path = None
                for step in steps:
                    if not isinstance(step, dict):
                        continue
                    uses = str(step.get("uses", ""))
                    run_cmd = str(step.get("run", ""))
                    with_cfg = step.get("with", {}) or {}
                    if "actions/setup-node" in uses:
                        node_ver = str(with_cfg.get("node-version", ""))
                    if "npm ci" in run_cmd:
                        has_npm_ci = True
                    if "npm run build" in run_cmd:
                        has_npm_build = True
                    if "actions/upload-pages-artifact" in uses:
                        upload_path = str(with_cfg.get("path", ""))

                if node_ver != "22":
                    errors.append(f"[WORKFLOW] setup-node node-version={node_ver!r}, expected '22'")
                if not has_npm_ci:
                    errors.append("[WORKFLOW] build job missing 'npm ci' step")
                if not PACKAGE_LOCK_PATH.is_file():
                    errors.append("[WORKFLOW] deploy.yml runs 'npm ci' but wiki/package-lock.json is missing")
                if not has_npm_build:
                    errors.append("[WORKFLOW] build job missing 'npm run build' step")
                if upload_path not in ("./dist", "dist"):
                    errors.append(f"[WORKFLOW] upload-pages-artifact path={upload_path!r}, expected './dist'")
                if deploy_job.get("needs") != "build":
                    errors.append(f"[WORKFLOW] deploy job needs={deploy_job.get('needs')!r}, expected 'build'")

                pkg = json.loads(PACKAGE_JSON_PATH.read_text(encoding="utf-8"))
                if "build" not in pkg.get("scripts", {}):
                    errors.append("[WORKFLOW] wiki/package.json missing scripts.build")
        except Exception as exc:
            errors.append(f"[WORKFLOW] Failed to parse deploy.yml: {exc}")

    # -------------------------------------------------------------------------
    # 6. CHECK GIT-TRACKABLE SIZE OF wiki/ (EXCLUDING node_modules, dist, .astro)
    # -------------------------------------------------------------------------
    excluded_dirs = {"node_modules", "dist", ".astro", ".git", "__pycache__"}
    excluded_files = {".DS_Store", "Thumbs.db"}

    tracked_files: list[tuple[int, str]] = []
    for root, dirs, files in os.walk(WIKI_DIR):
        dirs[:] = [d for d in dirs if d not in excluded_dirs]
        for fname in files:
            if fname in excluded_files:
                continue
            if fname == ".env" or (fname.startswith(".env.") and fname != ".env.example"):
                continue
            fpath = Path(root) / fname
            rel_p = fpath.relative_to(WIKI_DIR).as_posix()
            sz = fpath.stat().st_size
            tracked_files.append((sz, rel_p))

    total_bytes = sum(sz for sz, _ in tracked_files)
    total_mb = total_bytes / (1024 * 1024)
    oversized = [(sz, p) for sz, p in tracked_files if sz > 10 * 1024 * 1024]
    largest_files = sorted(tracked_files, reverse=True)[:5]

    if total_mb >= 25.0:
        errors.append(f"[SIZE] Git-trackable wiki/ size is {total_mb:.2f} MB (limit < 25 MB)")
    for sz, p in oversized:
        errors.append(f"[SIZE] File exceeds 10 MB limit: wiki/{p} ({sz / (1024 * 1024):.2f} MB)")

    # -------------------------------------------------------------------------
    # REPORT
    # -------------------------------------------------------------------------
    print("=" * 72)
    print("ADVENTUREPACK v2.0.2 ROYAL CODEX WIKI — QA DIST VERIFICATION REPORT")
    print("=" * 72)
    print(f"HTML Pages Built       : {len(html_files)} total ({len(actual_content_html)} content + {'404.html' if '404.html' in rel_html_set else 'MISSING 404'})")
    print(f"Sidebar Links Verified : {len(sidebar_links)} / {len(sidebar_links)} (+ homepage = {len(expected_content_html)})")
    print(f"Tags Audited           : <a>={total_a_tags}, <img>={total_img_tags}, <link>={total_link_tags}, <script>={total_script_tags}, gallery={total_gallery_imgs}")
    print(f"Link/Asset Defects     : broken_links={broken_links}, broken_anchors={broken_fragments}, unprefixed={unprefixed_links}, double_base={double_base_hits}, broken_assets={broken_assets}")
    print(f"Sitemap URLs           : {sitemap_urls} / {EXPECTED_CONTENT_PAGES}")
    print(f"Visible Text Defects   : {text_defect_hits}")
    print(f"CodexDatabase Tables   : {len(codex_instances)} (unique IDs: {len(codex_id_map)})")
    print(f"Codex Icons Verified   : {codex_icon_refs_checked} refs (missing: {codex_icon_missing})")
    print(f"Codex Cell Defects     : {codex_cell_defects}")
    print(f"Manifest Datasets      : {len(matched_manifest_datasets)} / {len(REQUIRED_MANIFEST_DATASETS) + 1} exact matches")
    print(f"Pagefind Index         : pagefind.js={'OK' if pf_js.is_file() else 'MISSING'}, page_count={pf_page_count}, fragments={len(pf_fragments)}, indices={len(pf_indices)}")
    print(f"Git-Trackable Size     : {total_mb:.2f} MB across {len(tracked_files)} files (oversized >10MB: {len(oversized)})")
    print("Largest Tracked Files  :")
    for sz, p in largest_files:
        print(f"  - {sz / (1024 * 1024):.2f} MB  wiki/{p}")

    print("\nCodexDatabase Inventory:")
    for inst in sorted(codex_instances, key=lambda x: (x["page"], x["id"])):
        print(f"  - {inst['id']:32s} | {inst['count']:4d} rows | {inst['page']}")

    if warnings:
        print(f"\nWARNINGS ({len(warnings)}):")
        for w in warnings:
            print(f"  [WARN] {w}")

    if errors:
        print(f"\nERRORS ({len(errors)}):")
        for e in errors[:100]:
            print(f"  [FAIL] {e}")
        if len(errors) > 100:
            print(f"  ... and {len(errors) - 100} more errors.")
        print("\nRESULT: FAILED")
        return 1

    print("\nRESULT: PASSED (0 ERRORS)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
