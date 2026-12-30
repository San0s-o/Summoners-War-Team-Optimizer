"""How hard a monster's skills hit and which stats they scale with, from the formulas in the monster catalog."""
from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from typing import TYPE_CHECKING, Dict, List, Mapping

if TYPE_CHECKING:
    from desktop_app.domain.models import Unit
    from desktop_app.domain.monster_db import MonsterDB

SCALING_STATS = ("HP", "ATK", "DEF", "SPD")
# Everything a formula can ask for besides the monster's own stats: an unhurt enemy with 30,000 HP and 200 SPD.
_ASSUMED = {
    "{MAX HP}": "HP", "{ATK}": "ATK", "{DEF}": "DEF", "{SPD}": "SPD", "{Current HP}": "HP",
    "{Current HP %}": "1", "{Missing HP}": "0", "{Attacker's Level}": "40",
    "{Target MAX HP}": "30000", "{Target Current HP %}": "1", "{Target SPD}": "200", "{Relative SPD}": "(SPD / 200 - 1)",
    "{Alive Enemies}": "3", "{Living Ally %}": "1", "{Alive Allies %}": "1",
    "TARGET_WIZARD_LIFE_RATE": "1", "ABSORPTION_TOT_CNT": "0",
}
_ENEMY_DEF_FACTOR = 0.25  # damage that gets through about 800 DEF: 1000 / (1140 + 3.5 * DEF)
_IGNORES_DEF = re.compile(r"(?<!chance to )\bignor(?:e|es|ing)\b[^.]{0,30}\bdefen[cs]e", re.I)
_DAMAGE_UP = re.compile(r"Damage \+(\d+)%")


@lru_cache(maxsize=None)
def _compiled(expression: str):
    return compile(expression, "<skill>", "eval")


@dataclass(frozen=True)
class SkillDamage:
    """One damage skill. The default is a plain ATK skill, for monsters without a known formula."""

    slot: int = 0
    expression: str = "ATK"  # all hits together, over SCALING_STATS
    skill_ups: float = 0.0  # adds to crit damage in the game's formula
    fixed: bool = False  # cannot crit
    ignores_def: bool = False

    def _base(self, stats: Mapping[str, float]) -> float:
        # Only names and arithmetic get this far, see parse_formula.
        return float(eval(_compiled(self.expression), {"__builtins__": {}}, {name: stats[name] for name in SCALING_STATS}))

    def _bonus(self, stats: Mapping[str, float]) -> float:
        return 1 + self.skill_ups + (0 if self.fixed else stats["CD"] * min(100, stats["CR"]) / 10000)

    def amount(self, stats: Mapping[str, float]) -> float:
        """Average damage of one use against 0 DEF, before buffs."""
        return self._base(stats) * self._bonus(stats)

    def gradient(self, stats: Mapping[str, float]) -> Dict[str, float]:
        """Damage gained per point of every stat at *stats*; CR below its cap."""
        out = {}
        for name in SCALING_STATS:
            step = max(1.0, stats[name] / 1000)
            higher, lower = ({**stats, name: stats[name] + side} for side in (step, -step))
            out[name] = (self._base(higher) - self._base(lower)) / (2 * step) * self._bonus(stats)
        crit = 0 if self.fixed else self._base(stats) / 10000
        return {**out, "CD": crit * min(100, stats["CR"]), "CR": crit * stats["CD"]}

    def shares(self, stats: Mapping[str, float]) -> Dict[str, float]:
        """How much a percent more of HP, ATK, DEF and SPD is worth, the strongest stat being 1."""
        gradient = self.gradient(stats)
        worth = {name: gradient[name] * stats[name] for name in SCALING_STATS}
        top = max(worth.values())
        return {name: value / top if top > 0 else 0.0 for name, value in worth.items()}


ATK_SKILL = SkillDamage()


def parse_formula(formula: str) -> str:
    """Catalog formula as an expression over SCALING_STATS, "" if it cannot be used."""
    text = str(formula or "").replace("(Fixed)", "")
    for name, value in _ASSUMED.items():
        text = text.replace(name, value)
    # The catalog is downloaded: nothing but numbers, + - * / ( ) and our own stats may be evaluated.
    if not re.fullmatch(r"[\w\s.+\-*/()]+", text) or "**" in text or "//" in text:
        return ""
    if not set(re.findall(r"[^\W\d]\w*", text)) & set(SCALING_STATS) or set(re.findall(r"[^\W\d]\w*", text)) - set(SCALING_STATS):
        return ""
    try:
        SkillDamage(expression=text.strip()).amount(dict.fromkeys((*SCALING_STATS, "CR", "CD"), 1000.0))
    except (ArithmeticError, SyntaxError, TypeError, ValueError):
        return ""
    return text.strip()


def typical_stats(unit: "Unit") -> Dict[str, float]:
    """Roughly what the monster has with damage runes; decides which skill is strongest."""
    return {
        "HP": unit.base_con * 15 * 1.8, "ATK": unit.base_atk * 2.5, "DEF": unit.base_def * 1.8, "SPD": unit.base_spd + 80,
        "CR": 90, "CD": 180,
    }


def damage_skills(unit: "Unit", monster_db: "MonsterDB") -> List[SkillDamage]:
    """The monster's active damage skills with its own skill-ups, strongest first; [] without catalog formulas."""
    found = []
    for skill_id, level in unit.skills:
        hits, formula = monster_db.skill_formulas.get(int(skill_id), (0, ""))
        expression = parse_formula(formula) if hits > 0 else ""
        if not expression:
            continue
        ups = monster_db.skill_upgrade_lines.get(int(skill_id), ())[:max(0, int(level) - 1)]
        found.append(SkillDamage(
            slot=monster_db.skill_slots.get(int(skill_id), 0),
            expression=f"{hits} * ({expression})",
            skill_ups=sum(int(match[1]) for line in ups if (match := _DAMAGE_UP.match(line))) / 100,
            fixed="(Fixed)" in formula,
            ignores_def=bool(_IGNORES_DEF.search(monster_db.skill_descriptions.get(int(skill_id), ""))),
        ))
    stats = typical_stats(unit)
    return sorted(found, key=lambda s: s.amount(stats) * (1 if s.fixed or s.ignores_def else _ENEMY_DEF_FACTOR), reverse=True)


def main_skill(unit: "Unit", monster_db: "MonsterDB", slot: int = 0) -> SkillDamage:
    """The skill damage is worked out with: the one in *slot* if the user chose one, otherwise the strongest."""
    skills = damage_skills(unit, monster_db)
    return next((s for s in skills if slot and s.slot == slot), skills[0] if skills else ATK_SKILL)


def skills_to_choose(unit: "Unit", monster_db: "MonsterDB") -> List[SkillDamage]:
    """The damage skills in slot order if it matters which one counts, [] if all of them want the same stats."""
    skills = damage_skills(unit, monster_db)
    stats = typical_stats(unit)
    wants = {(s.fixed, *(round(share, 1) for share in s.shares(stats).values())) for s in skills}
    return sorted(skills, key=lambda s: s.slot) if len(wants) > 1 else []
