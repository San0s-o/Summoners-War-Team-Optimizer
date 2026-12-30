from __future__ import annotations

import argparse
import json
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional
from urllib.parse import urljoin, urlsplit

import requests
from tqdm import tqdm


API_ROOT = "https://swarfarm.com/api/v2"
MONSTERS_ENDPOINT = f"{API_ROOT}/monsters/"  # paginated list
SKILLS_ENDPOINT = f"{API_ROOT}/skills/"  # paginated list
SKILL_ENDPOINT_TMPL = f"{API_ROOT}/skills/{{sid}}/"
EFFECT_ID_SPEED_BUFF = 5
EFFECT_ID_INCREASE_ATB = 17
CAPABILITIES_CACHE_VERSION = 4


@dataclass(frozen=True)
class MonsterRow:
    com2us_id: int
    name: str
    element: str
    archetype: str
    detail_url: Optional[str]
    leader_skill: Optional[Dict[str, Any]]
    skills: List[int]
    image_filename: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)


def _safe_int(x: Any, default: int = 0) -> int:
    try:
        return int(x)
    except Exception:
        return default


def _get_project_root() -> Path:
    # .../desktop_app/tools/update_monster_db.py -> tools -> desktop_app
    return Path(__file__).resolve().parents[1]


def _normalize_leader_skill(raw: Any) -> Optional[Dict[str, Any]]:
    if not isinstance(raw, dict):
        return None
    stat = str(raw.get("stat") or "").strip()
    if not stat:
        # Swarfarm v2 commonly returns leader skill as:
        # {"attribute":"Attack Speed","amount":33,"area":"Arena",...}
        attr = str(raw.get("attribute") or "").strip().lower()
        attr_to_stat = {
            "attack speed": "SPD%",
            "attack power": "ATK%",
            "attack": "ATK%",
            "defense": "DEF%",
            "def": "DEF%",
            "hp": "HP%",
            "critical rate": "CR%",
            "critical damage": "CD%",
            "resistance": "RES%",
            "accuracy": "ACC%",
        }
        stat = str(attr_to_stat.get(attr, "") or "")
    area = str(raw.get("area") or "General").strip() or "General"
    element = str(raw.get("element") or "").strip()
    amount = _safe_int(raw.get("amount"), 0)
    if not stat or amount <= 0:
        return None
    return {
        "stat": stat,
        "amount": int(amount),
        "area": area,
        "element": element,
    }


def _normalize_archetype(raw: Any) -> str:
    txt = str(raw or "").strip()
    if not txt:
        return "Unknown"
    key = txt.lower()
    mapping = {
        "attack": "Attack",
        "atk": "Attack",
        "offense": "Attack",
        "defense": "Defense",
        "defence": "Defense",
        "def": "Defense",
        "hp": "HP",
        "health": "HP",
        "support": "Support",
        "assist": "Support",
    }
    return str(mapping.get(key, txt))


def _parse_skill_ids(raw: Any) -> List[int]:
    out: List[int] = []
    seen: set[int] = set()
    for v in (raw or []):
        sid = 0
        if isinstance(v, dict):
            sid = _safe_int(v.get("id"), 0)
        elif isinstance(v, str):
            sid = _safe_int(v, 0)
            if sid <= 0:
                m = re.search(r"/skills/(\d+)/?$", v.strip())
                sid = _safe_int(m.group(1), 0) if m else 0
        else:
            sid = _safe_int(v, 0)
        if sid <= 0 or sid in seen:
            continue
        seen.add(sid)
        out.append(sid)
    return out


def _normalize_upgrade_lines(raw: Any) -> List[str]:
    if not isinstance(raw, list):
        return []
    out: List[str] = []
    for row in raw:
        txt = str(row or "").strip()
        if txt:
            out.append(txt)
    return out


def _skill_def_from_payload(payload: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "name": str(payload.get("name") or "").strip(),
        "max_level": max(1, _safe_int(payload.get("max_level"), 1)),
        "icon_filename": str(payload.get("icon_filename") or "").strip(),
        "description": str(payload.get("description") or "").strip(),
        "level_progress_description": _normalize_upgrade_lines(payload.get("level_progress_description")),
        "slot": _safe_int(payload.get("slot"), 0),
        "hits": 0 if payload.get("passive") else _safe_int(payload.get("hits"), 0),
        "formula": str(payload.get("multiplier_formula") or "").strip(),
    }


def _merge_skill_def_entry(current: Dict[str, Any], incoming: Dict[str, Any]) -> Dict[str, Any]:
    merged = dict(current or {})
    merged["hits"] = _safe_int(merged.get("hits"), 0) or _safe_int(incoming.get("hits"), 0)
    for key in ("name", "icon_filename", "description", "formula"):
        if not str(merged.get(key) or "").strip() and str(incoming.get(key) or "").strip():
            merged[key] = str(incoming.get(key) or "").strip()
    if int(merged.get("max_level") or 0) <= 0:
        merged["max_level"] = max(1, _safe_int(incoming.get("max_level"), 1))
    if int(merged.get("slot") or 0) <= 0 and int(incoming.get("slot") or 0) > 0:
        merged["slot"] = int(incoming.get("slot") or 0)
    existing_upgrades = _normalize_upgrade_lines(merged.get("level_progress_description"))
    incoming_upgrades = _normalize_upgrade_lines(incoming.get("level_progress_description"))
    if not existing_upgrades and incoming_upgrades:
        merged["level_progress_description"] = incoming_upgrades
    else:
        merged["level_progress_description"] = existing_upgrades
    merged["max_level"] = max(1, _safe_int(merged.get("max_level"), 1))
    merged["slot"] = max(0, _safe_int(merged.get("slot"), 0))
    return merged


_ATB_EFFECT = r"attack (?:bar|gauge)|turn instantly"
_SPD_EFFECT = r"attack speed"
_ONE_ALLY = re.compile(r"ally target|target ally|an ally\b|another ally|\bthe ally\b|ally's", re.I)
_ALL_ALLIES = re.compile(r"all (?:other )?allies|allies'", re.I)
_EFFECT_DOWN = re.compile(r"\b(?:decreas|reduc|absorb|reset)", re.I)


def _ally_effect_scope(description: str, effect: str) -> str:
    """'team', 'single' or '' for an ally effect (ATB boost, SPD buff), read from the in-game skill text.

    SWARFARM's aoe/single_target/all flags are unreliable here in both directions (Mephisto S2
    "Attack Bar of all allies" is flagged single, Resurge "an ally target's" all, and team skills
    that hit no enemy, like "Increases all allies' Attack Speed", are not aoe at all).
    """
    word = re.compile(effect, re.I)
    # "of the allies with full HP" counts: everyone has full HP at the opening.
    of_all = re.compile(rf"(?:{effect})s? of (?:all |the )?(?:other )?allies|allies'? (?:{effect})", re.I)
    their = re.compile(rf"\btheir (?:{effect})", re.I)
    scopes = set()
    previous = ""  # ally scope of the sentence before, for "... all allies. Additionally, increases their Attack Bar"
    for sentence in re.split(r"(?<=[.!?])\s+", (description or "").replace("\u2019", "'")):
        scope = (
            "team" if of_all.search(sentence)
            else "single" if _ONE_ALLY.search(sentence)
            else "team" if _ALL_ALLIES.search(sentence)
            else ""
        )
        if word.search(sentence):
            if not scope and their.search(sentence) and not _EFFECT_DOWN.search(sentence):
                scope = previous
            if scope:
                scopes.add(scope)
        previous = scope
    return "team" if "team" in scopes else ("single" if scopes else "")


def _capability_from_skill_payload(skill_payload: Dict[str, Any]) -> Dict[str, Any]:
    out: Dict[str, Any] = {
        "has_spd_buff": False,
        "has_atb_boost": False,
        "max_atb_boost_pct": 0,
        "spd_buff_skill_icon": "",
        "atb_boost_skill_icon": "",
        "atb_boost_single_target": False,
    }
    # Only active skills expose opening turn effects: team-wide SPD buffs and ATB boosts,
    # plus single-target ATB fills on an ally (e.g. Nezuko S3), flagged as such.
    if bool(skill_payload.get("passive", False)):
        return out
    description = str(skill_payload.get("description") or "")
    atb_scope = _ally_effect_scope(description, _ATB_EFFECT)
    spd_team = _ally_effect_scope(description, _SPD_EFFECT) == "team"
    icon_filename = str(skill_payload.get("icon_filename") or "")
    team_pct = single_pct = 0
    for effect_entry in list(skill_payload.get("effects") or []):
        if not isinstance(effect_entry, dict):
            continue
        if bool(effect_entry.get("self_effect", False)):
            continue
        effect_obj = dict(effect_entry.get("effect") or {})
        effect_id = _safe_int(effect_obj.get("id"), 0)
        qty = max(0, _safe_int(effect_entry.get("quantity"), 0)) or 100
        if effect_id == EFFECT_ID_SPEED_BUFF and spd_team:
            out["has_spd_buff"] = True
            if icon_filename:
                out["spd_buff_skill_icon"] = icon_filename
        if effect_id == EFFECT_ID_INCREASE_ATB:
            if atb_scope == "team":
                team_pct = max(team_pct, qty)
            elif atb_scope == "single":
                single_pct = max(single_pct, qty)
    if team_pct or single_pct:
        out["has_atb_boost"] = True
        out["max_atb_boost_pct"] = int(team_pct or single_pct)
        out["atb_boost_single_target"] = not team_pct
        if icon_filename:
            out["atb_boost_skill_icon"] = icon_filename
    return out


def _merge_turn_effect_caps(skill_caps: List[Dict[str, Any]]) -> Dict[str, Any]:
    out: Dict[str, Any] = {
        "has_spd_buff": False,
        "has_atb_boost": False,
        "max_atb_boost_pct": 0,
        "spd_buff_skill_icon": "",
        "atb_boost_skill_icon": "",
        "atb_boost_single_target": False,
    }
    for cap in (skill_caps or []):
        if bool(cap.get("has_spd_buff", False)) and not bool(out["has_spd_buff"]):
            out["spd_buff_skill_icon"] = str(cap.get("spd_buff_skill_icon", "") or "")
        out["has_spd_buff"] = bool(out["has_spd_buff"] or bool(cap.get("has_spd_buff", False)))
    # A team-wide ATB boost wins over a single-target fill for the opening.
    boosts = [cap for cap in (skill_caps or []) if bool(cap.get("has_atb_boost", False))]
    team = [cap for cap in boosts if not bool(cap.get("atb_boost_single_target", False))]
    chosen = team or boosts
    if chosen:
        best = max(chosen, key=lambda cap: int(cap.get("max_atb_boost_pct", 0) or 0))
        out["has_atb_boost"] = True
        out["max_atb_boost_pct"] = int(best.get("max_atb_boost_pct", 0) or 0) or 100
        out["atb_boost_skill_icon"] = str(best.get("atb_boost_skill_icon", "") or "")
        out["atb_boost_single_target"] = not team
    return out


def _http_get_json(session: requests.Session, url: str, params: Optional[dict] = None, retries: int = 5) -> dict:
    last_err: Optional[Exception] = None
    for i in range(retries):
        try:
            r = session.get(url, params=params, timeout=30)
            r.raise_for_status()
            return r.json()
        except Exception as e:
            last_err = e
            time.sleep(0.6 * (i + 1))
    raise RuntimeError(f"GET json failed: {url} ({last_err})")


def _http_download_file(session: requests.Session, url: str, out_path: Path, retries: int = 4) -> bool:
    """
    Downloads url to out_path. Returns True on success.
    """
    for i in range(retries):
        try:
            r = session.get(url, timeout=30, stream=True)
            if r.status_code == 404:
                return False
            r.raise_for_status()

            ctype = (r.headers.get("Content-Type") or "").lower()
            if ctype and ("image" not in ctype) and ("html" in ctype):
                return False

            out_path.parent.mkdir(parents=True, exist_ok=True)
            with out_path.open("wb") as f:
                for chunk in r.iter_content(chunk_size=1024 * 64):
                    if chunk:
                        f.write(chunk)
            return True
        except Exception:
            time.sleep(0.5 * (i + 1))
    # don't hard fail the whole run because one image failed
    return False


def _extract_image_url_from_detail(detail: dict) -> Optional[str]:
    """
    Try common SWARFARM fields.
    We accept absolute URLs directly, or filenames that we later map to base paths.
    """
    for key in ("image", "icon", "image_url", "icon_url"):
        v = detail.get(key)
        if isinstance(v, str) and v.startswith("http"):
            return v

    for key in ("image_filename", "icon_filename", "image_file", "icon_file"):
        v = detail.get(key)
        if isinstance(v, str) and v:
            # filename only
            return v

    # sometimes nested
    images = detail.get("images")
    if isinstance(images, dict):
        for key in ("icon", "image", "portrait"):
            v = images.get(key)
            if isinstance(v, str) and v:
                return v

    return None


def _candidate_icon_urls(com2us_id: int, maybe: str) -> List[str]:
    """
    Build candidates from either:
      - absolute url (returned as-is)
      - filename (join with possible static base paths)
    """
    if maybe.startswith("http"):
        return [maybe]

    filename = maybe.lstrip("/")

    # Common-ish SWARFARM static paths (we try multiple; first match wins)
    bases = [
        "https://swarfarm.com/static/herders/images/monsters/",
        "https://swarfarm.com/static/herders/images/monsters/large/",
        "https://swarfarm.com/static/bestiary/monsters/",
        "https://swarfarm.com/static/monsters/",
        "https://swarfarm.com/static/img/monsters/",
    ]
    urls = [b + filename for b in bases]

    # fallback: if filename missing extension, try png
    if "." not in filename:
        urls += [b + filename + ".png" for b in bases]

    # extra fallback: canonical local naming by com2us_id
    # (if the server uses <id>.png)
    urls += [b + f"{com2us_id}.png" for b in bases]

    # dedupe keep order
    seen = set()
    out = []
    for u in urls:
        if u not in seen:
            seen.add(u)
            out.append(u)
    return out


def _catalog_rows(
    session: requests.Session, endpoint: str, *, verify_complete: bool
) -> Iterator[Dict[str, Any]]:
    url = endpoint
    params = {"page": 1}
    expected_count: int | None = None
    seen_pages: set[str] = set()
    seen_ids: set[int] = set()
    origin = urlsplit(endpoint)
    while True:
        if url in seen_pages:
            raise RuntimeError(f"Repeated page from {endpoint}.")
        seen_pages.add(url)
        payload = _http_get_json(session, url, params=params)
        results = payload.get("results") if isinstance(payload, dict) else payload
        if not isinstance(results, list):
            raise RuntimeError(f"Expected a list of results from {endpoint}.")

        if verify_complete:
            count = payload.get("count") if isinstance(payload, dict) else None
            if not isinstance(count, int) or count <= 0 or count != (expected_count or count):
                raise RuntimeError(f"Inconsistent catalog count from {endpoint}.")
            expected_count = count
        for row in results:
            if verify_complete:
                row_id = _safe_int(row.get("id")) if isinstance(row, dict) else 0
                if row_id <= 0 or row_id in seen_ids:
                    raise RuntimeError(f"Invalid or duplicate catalog row from {endpoint}.")
                seen_ids.add(row_id)
            if isinstance(row, dict):
                yield row

        nxt = payload.get("next") if isinstance(payload, dict) else None
        if not nxt:
            if verify_complete and len(seen_ids) != expected_count:
                raise RuntimeError(f"Incomplete catalog from {endpoint}: {len(seen_ids)}/{expected_count}.")
            break

        url = urljoin(endpoint, nxt)
        next_page = urlsplit(url)
        if (next_page.scheme, next_page.netloc, next_page.path) != (origin.scheme, origin.netloc, origin.path):
            raise RuntimeError(f"Unexpected catalog pagination URL from {endpoint}.")
        params = None


def fetch_all_monsters(session: requests.Session, *, verify_complete: bool = False) -> List[MonsterRow]:
    """Pull all monsters from the paginated endpoint."""
    out: List[MonsterRow] = []
    for row in _catalog_rows(session, MONSTERS_ENDPOINT, verify_complete=verify_complete):
        com2us_id = _safe_int(row.get("com2us_id"))
        name = str(row.get("name") or "").strip()
        if com2us_id <= 0 or not name:
            continue
        out.append(MonsterRow(
            com2us_id=com2us_id,
            name=name,
            element=str(row.get("element") or "").strip() or "Unknown",
            archetype=_normalize_archetype(row.get("archetype")),
            detail_url=row.get("url") if isinstance(row.get("url"), str) else None,
            leader_skill=_normalize_leader_skill(row.get("leader_skill")),
            skills=_parse_skill_ids(row.get("skills")),
            image_filename=str(row.get("image_filename") or "").strip(),
            metadata={
                key: row[key]
                for key in ("base_stars", "natural_stars", "awaken_level", "can_awaken",
                            "obtainable", "family_id", "homunculus", "skill_group_id",
                            "max_lvl_hp", "max_lvl_attack", "max_lvl_defense", "speed",
                            "crit_rate", "crit_damage", "resistance", "accuracy")
                if key in row
            },
        ))
    return out


def fetch_all_skills(
    session: requests.Session, *, verify_complete: bool = False
) -> tuple[Dict[int, Dict[str, Any]], set[int], Dict[int, Dict[str, Any]], Dict[int, Dict[str, Any]]]:
    """
    Pulls all skills from paginated endpoint.
    Returns:
      - capabilities by swarfarm skill_id
      - swarfarm skill_ids that contained an explicit 'effects' field in payload
      - skill_defs by SW com2us_id: {"max_level": int, "icon_filename": str}
    """
    caps_by_skill_id: Dict[int, Dict[str, Any]] = {}
    detailed_skill_ids: set[int] = set()
    skill_defs_by_sw_id: Dict[int, Dict[str, Any]] = {}
    skill_meta_by_swarfarm_id: Dict[int, Dict[str, Any]] = {}

    for row in _catalog_rows(session, SKILLS_ENDPOINT, verify_complete=verify_complete):
        sid = _safe_int(row.get("id"), 0)
        if sid <= 0:
            continue
        if "effects" in row:
            detailed_skill_ids.add(sid)
        caps_by_skill_id[sid] = _capability_from_skill_payload(row)

        sw_id = _safe_int(row.get("com2us_id"), 0)
        if sw_id > 0:
            incoming = _skill_def_from_payload(row)
            skill_defs_by_sw_id[sw_id] = _merge_skill_def_entry(skill_defs_by_sw_id.get(sw_id, {}), incoming)
        skill_meta_by_swarfarm_id[sid] = {
            "swarfarm_id": sid,
            "com2us_id": sw_id,
            "slot": _safe_int(row.get("slot"), 0),
        }

    return caps_by_skill_id, detailed_skill_ids, skill_defs_by_sw_id, skill_meta_by_swarfarm_id


def monster_record(
    monster: MonsterRow,
    icon_path: str,
    skill_caps: Dict[int, Dict[str, Any]],
    skill_defs: Dict[int, Dict[str, Any]],
    skill_meta: Dict[int, Dict[str, Any]],
) -> Dict[str, Any]:
    skills = []
    for sid in monster.skills:
        meta = skill_meta.get(sid, {})
        com2us_skill_id = _safe_int(meta.get("com2us_id"))
        if com2us_skill_id <= 0:
            continue
        skill_entry = skill_defs.get(com2us_skill_id, {})
        skills.append({
            "skill_id": com2us_skill_id,
            "swarfarm_id": sid,
            "slot": _safe_int(meta.get("slot"), _safe_int(skill_entry.get("slot"))),
        })
    return {
        "com2us_id": monster.com2us_id,
        "name": monster.name,
        "element": monster.element,
        "archetype": monster.archetype,
        "icon": icon_path,
        "leader_skill": monster.leader_skill,
        "skills": skills,
        "turn_effect_capabilities": _merge_turn_effect_caps(
            [skill_caps.get(sid, {}) for sid in monster.skills]
        ),
    }


def update_db_and_icons(download_icons: bool = True) -> int:
    root = _get_project_root()
    assets_dir = root / "assets"
    icons_dir = assets_dir / "icons"
    db_path = assets_dir / "monsters.json"

    assets_dir.mkdir(parents=True, exist_ok=True)
    icons_dir.mkdir(parents=True, exist_ok=True)

    session = requests.Session()
    session.headers.update(
        {
            "User-Agent": "SWOP2-MonsterDB-Updater/1.0",
            "Accept": "application/json,text/plain,*/*",
        }
    )

    print(f"Fetching monsters from {MONSTERS_ENDPOINT}")
    monsters = fetch_all_monsters(session)
    print(f"Got {len(monsters)} monsters")
    skill_ids_all = sorted({int(sid) for m in monsters for sid in (m.skills or []) if int(sid) > 0})
    skill_caps_by_id: Dict[int, Dict[str, Any]] = {}
    skill_ids_with_effects: set[int] = set()
    skill_defs_by_sw_id: Dict[int, Dict[str, Any]] = {}
    skill_meta_by_swarfarm_id: Dict[int, Dict[str, Any]] = {}
    try:
        print(f"Fetching skills from {SKILLS_ENDPOINT}")
        skill_caps_by_id, skill_ids_with_effects, skill_defs_by_sw_id, skill_meta_by_swarfarm_id = fetch_all_skills(session)
        print(f"Got {len(skill_caps_by_id)} skills ({len(skill_defs_by_sw_id)} with SW com2us_id)")
    except Exception as exc:
        print(f"WARNING: skills bulk fetch failed, fallback to per-skill detail ({exc})")
        skill_caps_by_id = {}
        skill_ids_with_effects = set()
        skill_defs_by_sw_id = {}

    missing_or_undetailed_skill_ids = [
        int(sid)
        for sid in skill_ids_all
        if int(sid) not in skill_caps_by_id or int(sid) not in skill_ids_with_effects
    ]
    for sid in tqdm(missing_or_undetailed_skill_ids, desc="Fetching missing skill effects", unit="skill"):
        try:
            skill_payload = _http_get_json(session, SKILL_ENDPOINT_TMPL.format(sid=int(sid)))
            skill_caps_by_id[int(sid)] = _capability_from_skill_payload(skill_payload)
            sw_id = _safe_int(skill_payload.get("com2us_id"), 0)
            if sw_id > 0:
                incoming = _skill_def_from_payload(skill_payload)
                skill_defs_by_sw_id[sw_id] = _merge_skill_def_entry(skill_defs_by_sw_id.get(sw_id, {}), incoming)
            skill_meta_by_swarfarm_id[int(sid)] = {
                "swarfarm_id": int(sid),
                "com2us_id": int(sw_id),
                "slot": _safe_int(skill_payload.get("slot"), 0),
            }
        except Exception:
            skill_caps_by_id[int(sid)] = {"has_spd_buff": False, "has_atb_boost": False, "max_atb_boost_pct": 0}

    rows_out: List[Dict[str, Any]] = []
    missing_icons: List[int] = []

    for m in tqdm(monsters, desc="Downloading icons", unit="monster"):
        # Build DB row
        icon_rel = f"icons/{m.com2us_id}.png"
        icon_abs = icons_dir / f"{m.com2us_id}.png"

        # Download icon if not cached
        ok_icon = icon_abs.exists()

        # Resolve icon URL: try detail endpoint first (more fields)
        img_hint: Optional[str] = None
        if download_icons and not ok_icon:
            if m.detail_url:
                try:
                    detail = _http_get_json(session, m.detail_url)
                    img_hint = _extract_image_url_from_detail(detail)
                except Exception:
                    img_hint = None

            # If we still have no hint, fallback to just com2us_id.png attempts
            if not img_hint:
                img_hint = f"{m.com2us_id}.png"

            # Try candidates until one downloads
            for cand in _candidate_icon_urls(m.com2us_id, img_hint):
                if _http_download_file(session, cand, icon_abs):
                    ok_icon = True
                    break

        if not ok_icon:
            missing_icons.append(m.com2us_id)
            # keep icon empty so UI shows without icon
            icon_rel = ""

        rows_out.append(monster_record(
            m, icon_rel, skill_caps_by_id, skill_defs_by_sw_id, skill_meta_by_swarfarm_id
        ))

    # Write monsters.json
    payload = {
        "version": time.strftime("%Y-%m-%d"),
        "source": "swarfarm api v2",
        "monsters": rows_out,
    }
    db_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote DB: {db_path}")

    # Write capabilities cache (used at runtime for skill icon references)
    caps_cache_path = root / "config" / "monster_turn_effect_capabilities.json"
    caps_by_com2us_id: Dict[str, Dict[str, Any]] = {}
    for row in rows_out:
        cid = str(int(row.get("com2us_id", 0)))
        caps_by_com2us_id[cid] = dict(row.get("turn_effect_capabilities") or {})
    caps_by_skill_id: Dict[str, Dict[str, Any]] = {
        str(int(sid)): dict(cap) for sid, cap in skill_caps_by_id.items()
    }
    caps_cache_payload = {
        "version": CAPABILITIES_CACHE_VERSION,
        "by_com2us_id": caps_by_com2us_id,
        "by_skill_id": caps_by_skill_id,
    }
    caps_cache_path.write_text(json.dumps(caps_cache_payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote capabilities cache: {caps_cache_path}")

    speed_lead_cache_path = root / "config" / "arena_speed_lead_cache.json"
    archetype_cache_path = root / "config" / "arena_archetype_cache.json"
    speed_lead_cache: Dict[str, int] = {}
    archetype_cache: Dict[str, str] = {}
    for row in rows_out:
        cid_i = int(row.get("com2us_id", 0) or 0)
        if cid_i <= 0:
            continue
        cid = str(cid_i)
        ls = dict(row.get("leader_skill") or {})
        stat = str(ls.get("stat") or "").strip().upper()
        area = str(ls.get("area") or "").strip()
        amount = _safe_int(ls.get("amount"), 0)
        if stat == "SPD%" and area in ("Arena", "General") and amount > 0:
            speed_lead_cache[cid] = int(amount)
        archetype = str(row.get("archetype") or "").strip()
        if archetype and archetype.lower() != "unknown":
            archetype_cache[cid] = archetype
    speed_lead_cache_path.write_text(json.dumps(speed_lead_cache, ensure_ascii=False, indent=2), encoding="utf-8")
    archetype_cache_path.write_text(json.dumps(archetype_cache, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote speed-lead cache: {speed_lead_cache_path}")
    print(f"Wrote archetype cache: {archetype_cache_path}")

    # Write skill_defs.json (SW com2us_id → max_level + icon_filename)
    skill_defs_path = assets_dir / "skill_defs.json"
    skill_defs_payload = {
        "version": time.strftime("%Y-%m-%d"),
        "source": "swarfarm api v2",
        "skills": {str(sw_id): defs for sw_id, defs in sorted(skill_defs_by_sw_id.items())},
    }
    skill_defs_path.write_text(json.dumps(skill_defs_payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote skill defs: {skill_defs_path} ({len(skill_defs_by_sw_id)} skills)")

    # Sync skill_defs.json to Android assets
    android_assets = root.parents[2] / "android" / "app" / "src" / "main" / "assets"
    android_skill_defs = android_assets / "skill_defs.json"
    if android_assets.is_dir():
        import shutil
        shutil.copy2(skill_defs_path, android_skill_defs)
        print(f"Synced skill defs to Android: {android_skill_defs}")

    # Download skill icons (all unique icon_filename values from skill defs + existing caps)
    skill_icons_dir = assets_dir / "skills"
    skill_icons_dir.mkdir(parents=True, exist_ok=True)
    skill_icon_filenames: set[str] = set()
    for cap in caps_by_com2us_id.values():
        for key in ("spd_buff_skill_icon", "atb_boost_skill_icon"):
            fname = str(cap.get(key) or "")
            if fname:
                skill_icon_filenames.add(fname)
    for defs in skill_defs_by_sw_id.values():
        fname = str(defs.get("icon_filename") or "")
        if fname:
            skill_icon_filenames.add(fname)
    skill_icon_bases = ["https://swarfarm.com/static/herders/images/skills/"]
    missing_skill_icons: List[str] = []
    for fname in tqdm(sorted(skill_icon_filenames), desc="Downloading skill icons", unit="icon"):
        local = skill_icons_dir / fname
        if local.exists():
            continue
        downloaded = False
        for base in skill_icon_bases:
            if _http_download_file(session, base + fname, local):
                downloaded = True
                break
        if not downloaded:
            missing_skill_icons.append(fname)
    if missing_skill_icons:
        print(f"WARNING: Missing skill icons: {len(missing_skill_icons)} (first 20: {missing_skill_icons[:20]})")
    else:
        print(f"All {len(skill_icon_filenames)} skill icons downloaded.")

    if download_icons and missing_icons:
        print(f"WARNING: Missing icons for {len(missing_icons)} monsters (showing first 30): {missing_icons[:30]}")
        print("You can re-run the script later; it will skip already-downloaded icons.")
    elif download_icons:
        print("All monster icons downloaded.")
    else:
        print("Icon download skipped (--skip-icons).")

    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Update local monster database (names, elements, icons, turn effects).")
    parser.add_argument("--skip-icons", action="store_true", help="Skip icon downloads (faster).")
    args = parser.parse_args()
    raise SystemExit(update_db_and_icons(download_icons=not bool(args.skip_icons)))
