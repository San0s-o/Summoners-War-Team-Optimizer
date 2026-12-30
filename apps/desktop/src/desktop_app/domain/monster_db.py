from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional, Any, List, Tuple

from desktop_app.domain.models import Unit
from desktop_app.domain.monster_catalog import CATALOG_FILENAME, decode_catalog


@dataclass(frozen=True)
class LeaderSkill:
    stat: str       # "HP%", "ATK%", "DEF%", "SPD%", "CR%", "CD%", "RES%", "ACC%"
    amount: int     # percentage value
    area: str       # "General", "Arena", "Guild", "Dungeon", "Element"
    element: str    # only monsters of this element get it, e.g. "Fire"; "" = everyone


def lead_areas_for_pool(pool_mode: str) -> Tuple[str, ...]:
    """Arena leads only work in Arena (and RTA), Guild leads in Siege/WGB."""
    arena = str(pool_mode or "").strip().lower() in ("arena", "rta")
    return ("Arena", "General") if arena else ("Guild", "General")


def lead_counts(lead: Optional[LeaderSkill], pool_mode: str) -> bool:
    """Element leads work in every content, Dungeon leads in none of ours."""
    return lead is not None and (lead.area == "Element" or lead.area in lead_areas_for_pool(pool_mode))


def leader_bonus(lead: Optional[LeaderSkill], unit: Unit, element: str) -> Dict[str, int]:
    """What the team's leader skill adds to one monster: {"ATK": 297}, in points for CR/CD/RES/ACC."""
    if lead is None or (lead.element and lead.element != element):
        return {}
    stat = lead.stat.rstrip("%")
    base = {"HP": unit.base_con * 15, "ATK": unit.base_atk, "DEF": unit.base_def, "SPD": unit.base_spd}.get(stat)
    return {stat: int(lead.amount) if base is None else int(base * lead.amount / 100)}


@dataclass(frozen=True)
class MonsterInfo:
    com2us_id: int
    name: str
    element: str            # Fire/Wind/Water/Light/Dark/Unknown
    archetype: str          # Attack/Defense/HP/Support/Unknown
    icon: str               # relative path like "icons/13403.png" or ""
    leader_skill: Optional[LeaderSkill] = None
    turn_effect_capabilities: Dict[str, int | bool | str] | None = None
    base_stars: int = 0
    natural_stars: int = 0
    awaken_level: int = 0
    can_awaken: bool = False
    obtainable: bool = True
    family_id: int = 0
    homunculus: bool = False
    skills: Tuple[int, ...] = ()


class MonsterDB:
    """
    Offline Monster DB:
      app/assets/monsters.json

    Schema:
    {
      "version": "2026-02-08",
      "monsters": [
        {
          "com2us_id": 13403, "name": "Lushen", "element": "Wind",
          "icon": "icons/13403.png",
          "leader_skill": {"stat": "ATK%", "amount": 33, "area": "Arena"},
          "turn_effect_capabilities": {"has_spd_buff": false, "has_atb_boost": true, "max_atb_boost_pct": 30}
        },
        ...
      ]
    }
    """
    def __init__(
        self, db_path: str | Path, meta_path: str | Path | None = None, *, catalog_dir: Path | None = None
    ):
        self.db_path = Path(db_path)
        self.meta_path = Path(meta_path) if meta_path else self.db_path.with_name("monster_meta.json")
        self.skill_defs_path = self.db_path.with_name("skill_defs.json")
        self.catalog_dir = catalog_dir
        self.catalog_loaded = False
        self._by_id: Dict[int, MonsterInfo] = {}
        # SW com2us skill ID → max_level / icon_filename / name (from skill_defs.json)
        self.skill_max_levels: Dict[int, int] = {}
        self.skill_icons: Dict[int, str] = {}
        self.skill_names: Dict[int, str] = {}
        self.skill_descriptions: Dict[int, str] = {}
        self.skill_upgrade_lines: Dict[int, Tuple[str, ...]] = {}
        self.skill_slots: Dict[int, int] = {}
        self.skill_formulas: Dict[int, Tuple[int, str]] = {}  # active damage skills: hits, SWARFARM formula per hit

    def load(self) -> None:
        self._by_id = {}
        self.skill_max_levels = {}
        self.skill_icons = {}
        self.skill_names = {}
        self.skill_descriptions = {}
        self.skill_upgrade_lines = {}
        self.skill_slots = {}
        self.skill_formulas = {}
        raw = None
        if self.catalog_dir is not None:
            try:
                raw = decode_catalog((self.catalog_dir / CATALOG_FILENAME).read_bytes())
            except (OSError, EOFError, ValueError):
                pass
        self.catalog_loaded = raw is not None
        self._load_skill_defs(raw)
        if raw is None:
            if not self.db_path.exists():
                return
            raw = json.loads(self.db_path.read_text(encoding="utf-8", errors="replace"))
        meta_by_id = {} if self.catalog_loaded else self._load_meta_by_id()
        for m in raw.get("monsters", []) or []:
            try:
                mid = int(m.get("com2us_id") or 0)
                if mid <= 0:
                    continue
                meta = dict(meta_by_id.get(mid) or {})
                ls = self._parse_leader_skill(m)
                info = MonsterInfo(
                    com2us_id=mid,
                    name=str(m.get("name") or "").strip() or f"#{mid}",
                    element=str(m.get("element") or "Unknown").strip() or "Unknown",
                    archetype=str(m.get("archetype") or "Unknown").strip() or "Unknown",
                    icon=f"icons/{mid}.png" if self.catalog_loaded else str(m.get("icon") or "").strip(),
                    leader_skill=ls,
                    turn_effect_capabilities=self._parse_turn_effect_capabilities(m),
                    base_stars=self._safe_int(meta.get("base_stars") or m.get("base_stars"), 0),
                    natural_stars=self._safe_int(meta.get("natural_stars") or m.get("natural_stars"), 0),
                    awaken_level=self._safe_int(meta.get("awaken_level") or m.get("awaken_level"), 0),
                    can_awaken=self._safe_bool(meta.get("can_awaken", m.get("can_awaken"))),
                    obtainable=self._safe_bool(meta.get("obtainable", m.get("obtainable")), True),
                    family_id=self._safe_int(meta.get("family_id") or m.get("family_id"), 0),
                    homunculus=self._safe_bool(meta.get("homunculus", m.get("homunculus"))),
                    skills=self._parse_monster_skill_ids(m.get("skills")),
                )
                self._by_id[mid] = info
            except Exception:
                continue

    def asset_path(self, relative: str | Path, bundled_dir: Path | None = None) -> Path | None:
        path = Path(relative)
        if path.anchor or ".." in path.parts:
            return None
        if self.catalog_loaded and self.catalog_dir is not None:
            cached = self.catalog_dir / path
            if cached.is_file():
                return cached
        bundled = (bundled_dir or self.db_path.parent) / path
        return bundled if bundled.is_file() else None

    def _load_skill_defs(self, raw: dict | None = None) -> None:
        """Load skill_defs.json (SW com2us_id → max_level + icon_filename)."""
        try:
            if raw is None:
                raw = json.loads(self.skill_defs_path.read_text(encoding="utf-8", errors="replace"))
            skills = raw.get("skills") or {}
            for key, entry in skills.items():
                if not isinstance(entry, dict):
                    continue
                try:
                    sw_id = int(key)
                except Exception:
                    continue
                max_lvl = self._safe_int(entry.get("max_level"), 1)
                self.skill_max_levels[sw_id] = max(1, max_lvl)
                icon = str(entry.get("icon_filename") or "").strip().removesuffix(".png")
                if icon:
                    self.skill_icons[sw_id] = icon
                name = str(entry.get("name") or "").strip()
                if name:
                    self.skill_names[sw_id] = name
                description = str(entry.get("description") or "").strip()
                if description:
                    self.skill_descriptions[sw_id] = description
                upgrades_raw = entry.get("level_progress_description")
                if isinstance(upgrades_raw, list):
                    upgrades = tuple(str(x).strip() for x in upgrades_raw if str(x).strip())
                    if upgrades:
                        self.skill_upgrade_lines[sw_id] = upgrades
                slot = self._safe_int(entry.get("slot"), 0)
                if slot > 0:
                    self.skill_slots[sw_id] = slot
                hits, formula = self._safe_int(entry.get("hits"), 0), str(entry.get("formula") or "").strip()
                if hits > 0 and formula:
                    self.skill_formulas[sw_id] = (hits, formula)
        except Exception:
            pass

    def _load_meta_by_id(self) -> Dict[int, Dict[str, Any]]:
        if not self.meta_path.exists():
            return {}
        try:
            raw = json.loads(self.meta_path.read_text(encoding="utf-8", errors="replace"))
            by_id_raw = raw.get("by_com2us_id", raw)
            if not isinstance(by_id_raw, dict):
                return {}
            out: Dict[int, Dict[str, Any]] = {}
            for key, row in dict(by_id_raw).items():
                if not isinstance(row, dict):
                    continue
                try:
                    mid = int(key)
                except Exception:
                    continue
                if mid > 0:
                    out[mid] = dict(row)
            return out
        except Exception:
            return {}

    @staticmethod
    def _safe_int(value: Any, default: int = 0) -> int:
        try:
            return int(value)
        except Exception:
            return int(default)

    @staticmethod
    def _safe_bool(value: Any, default: bool = False) -> bool:
        if isinstance(value, bool):
            return bool(value)
        if value is None:
            return bool(default)
        if isinstance(value, (int, float)):
            return bool(value)
        txt = str(value).strip().lower()
        if txt in ("1", "true", "yes", "y"):
            return True
        if txt in ("0", "false", "no", "n"):
            return False
        return bool(default)

    def get(self, com2us_id: int) -> Optional[MonsterInfo]:
        return self._by_id.get(int(com2us_id))

    def all_monsters(self) -> List[MonsterInfo]:
        return list(self._by_id.values())

    def form_variants_for(self, com2us_id: int) -> List[MonsterInfo]:
        base = self.get(com2us_id)
        if not base:
            return []
        same_name = str(base.name or "").strip().lower()
        same_element = str(base.element or "").strip().lower()
        same_nat = int(base.natural_stars or 0)
        variants: List[MonsterInfo] = []
        seen: set[int] = set()
        for info in self._by_id.values():
            if int(info.com2us_id or 0) in seen:
                continue
            if str(info.name or "").strip().lower() != same_name:
                continue
            if str(info.element or "").strip().lower() != same_element:
                continue
            if same_nat > 0 and int(info.natural_stars or 0) != same_nat:
                continue
            seen.add(int(info.com2us_id))
            variants.append(info)
        if len(variants) <= 1:
            return [base]
        variants.sort(
            key=lambda x: (
                0 if int(x.com2us_id or 0) == int(base.com2us_id or 0) else 1,
                0 if bool(x.obtainable) else 1,
                int(x.awaken_level or 0),
                int(x.com2us_id or 0),
            )
        )
        return variants

    def name_for(self, com2us_id: int) -> str:
        info = self.get(com2us_id)
        return info.name if info else f"#{com2us_id}"

    def element_for(self, com2us_id: int) -> str:
        info = self.get(com2us_id)
        return info.element if info else "Unknown"

    def icon_path_for(self, com2us_id: int) -> str:
        info = self.get(com2us_id)
        return info.icon if info else ""

    def archetype_for(self, com2us_id: int) -> str:
        info = self.get(com2us_id)
        return str(info.archetype or "Unknown") if info else "Unknown"

    def base_stars_for(self, com2us_id: int) -> int:
        info = self.get(com2us_id)
        return int(info.base_stars or 0) if info else 0

    def natural_stars_for(self, com2us_id: int) -> int:
        info = self.get(com2us_id)
        return int(info.natural_stars or 0) if info else 0

    def awaken_level_for(self, com2us_id: int) -> int:
        info = self.get(com2us_id)
        return int(info.awaken_level or 0) if info else 0

    def is_awakened_for(self, com2us_id: int) -> bool:
        return self.awaken_level_for(com2us_id) > 0

    def leader_skill_for(self, com2us_id: int) -> Optional[LeaderSkill]:
        info = self.get(com2us_id)
        return info.leader_skill if info else None

    def turn_effect_capability_for(self, com2us_id: int) -> Dict[str, int | bool | str]:
        info = self.get(com2us_id)
        if not info:
            return {
                "has_spd_buff": False,
                "has_atb_boost": False,
                "max_atb_boost_pct": 0,
                "spd_buff_skill_icon": "",
                "atb_boost_skill_icon": "",
                "atb_boost_single_target": False,
            }
        raw = dict(info.turn_effect_capabilities or {})
        return {
            "has_spd_buff": bool(raw.get("has_spd_buff", False)),
            "has_atb_boost": bool(raw.get("has_atb_boost", False)),
            "max_atb_boost_pct": int(raw.get("max_atb_boost_pct", 0) or 0),
            "spd_buff_skill_icon": str(raw.get("spd_buff_skill_icon", "") or ""),
            "atb_boost_skill_icon": str(raw.get("atb_boost_skill_icon", "") or ""),
            "atb_boost_single_target": bool(raw.get("atb_boost_single_target", False)),
        }

    @staticmethod
    def _parse_leader_skill(raw: Dict[str, Any]) -> Optional[LeaderSkill]:
        ls = raw.get("leader_skill")
        if not ls or not isinstance(ls, dict):
            return None
        stat = str(ls.get("stat") or "").strip()
        if not stat:
            attr = str(ls.get("attribute") or "").strip().lower()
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
        amount = 0
        try:
            amount = max(0, int(ls.get("amount") or 0))
        except Exception:
            pass
        if not stat or amount <= 0:
            return None
        area = str(ls.get("area") or "General").strip()
        element = str(ls.get("element") or "").strip()
        return LeaderSkill(stat=stat, amount=amount, area=area, element=element)

    @staticmethod
    def _parse_turn_effect_capabilities(raw: Dict[str, Any]) -> Dict[str, int | bool | str]:
        data = raw.get("turn_effect_capabilities")
        if not isinstance(data, dict):
            data = raw.get("turn_effects")
        if not isinstance(data, dict):
            data = raw
        has_spd_buff = bool(data.get("has_spd_buff", False))
        has_atb_boost = bool(data.get("has_atb_boost", False))
        max_atb = int(data.get("max_atb_boost_pct", 0) or 0)
        if has_atb_boost and max_atb <= 0:
            max_atb = 100
        return {
            "has_spd_buff": has_spd_buff,
            "has_atb_boost": has_atb_boost,
            "max_atb_boost_pct": max(0, int(max_atb)),
            "spd_buff_skill_icon": str(data.get("spd_buff_skill_icon", "") or ""),
            "atb_boost_skill_icon": str(data.get("atb_boost_skill_icon", "") or ""),
            "atb_boost_single_target": has_atb_boost and bool(data.get("atb_boost_single_target", False)),
        }

    @staticmethod
    def _parse_monster_skill_ids(raw: Any) -> Tuple[int, ...]:
        out: List[int] = []
        seen: set[int] = set()
        for entry in (raw or []):
            sid = 0
            if isinstance(entry, dict):
                sid = MonsterDB._safe_int(entry.get("skill_id"), 0)
                if sid <= 0:
                    sid = MonsterDB._safe_int(entry.get("com2us_id"), 0)
            else:
                sid = MonsterDB._safe_int(entry, 0)
            if sid <= 0 or sid in seen:
                continue
            seen.add(sid)
            out.append(sid)
        return tuple(out)
