"""Builder cards, the values they show, and the set chips of the monster cards."""
from dataclasses import replace
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QIcon, QStandardItem, QStandardItemModel
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel

from desktop_app.domain.models import AccountData, Artifact, Relic, Rune, Unit
from desktop_app.domain.monster_db import MonsterInfo
from desktop_app.domain.presets import set_progress
from desktop_app.i18n import tr
from desktop_app.ui.dialogs.monster_detail_dialog import MonsterDetailDialog
from desktop_app.ui.main_window_sections import account_units_section as units
from desktop_app.ui.main_window_sections import off_optimizer_actions as off
from desktop_app.ui.main_window_sections import optimizer_context
from desktop_app.ui.monster_collection_widget import MonsterCollectionWidget
from desktop_app.ui.siege_cards_widget import _ASSETS, _STAR_SLOTS, RuneStar, _artifact_rich_tooltip, _relic_tooltip, rune_icon
from desktop_app.ui.widgets.def_board import DefBoard, DefCard, ToggleSwitch
from desktop_app.ui.widgets.selection_combos import _UnitSearchComboBox

VIOLENT, WILL, DESPAIR, SHIELD, INTANGIBLE = 13, 15, 10, 16, 25


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    return QApplication.instance() or QApplication([])


def _spd_rune(rune_id, spd, owner=0):
    return Rune(rune_id=rune_id, slot_no=2, set_id=WILL, rank=6, rune_class=6, upgrade_curr=15, pri_eff=(8, spd),
                prefix_eff=(0, 0), sec_eff=[], occupied_type=1 if owner else 0, occupied_id=owner)


def _account():
    account = AccountData(units_by_id={
        uid: Unit(uid, 30000 + uid, 1, 40, 6, 700, 700, 700, 100, 15, 0, 15, 50) for uid in range(1, 40)
    })
    account.runes = [_spd_rune(1, 10, owner=1), _spd_rune(2, 42)]
    account.guild_rune_equip = {1: [2]}
    return account


def test_builder_shows_the_speed_of_the_runes_that_content_uses(app):
    window = SimpleNamespace(
        account=_account(), _unit_text_cache_by_uid={}, _icon_for_master_id=lambda _mid: QIcon(),
        monster_db=SimpleNamespace(name_for=lambda mid: f"M{mid}", element_for=lambda _mid: "Fire"),
    )

    def spd(mode, uid):
        model = units.build_unit_combo_model(window, mode)
        row = window._unit_combo_index_by_uid[uid]
        assert f"{model.item(row).data(units.SPD_ROLE)} SPD" in model.item(row).text()
        return model.item(row).data(units.SPD_ROLE)

    assert spd("pve", 1) == 110
    assert spd("siege", 1) == 142
    assert spd("siege", 2) == 100  # nothing equipped anywhere


def test_only_complete_sets_count_as_active():
    assert set_progress([VIOLENT] * 3 + [WILL] * 3) == [(WILL, 3, 2, True), (VIOLENT, 3, 4, False)]
    # one Intangible rune completes the one set that lacks a single piece
    assert set_progress([DESPAIR] * 4 + [INTANGIBLE, SHIELD]) == [
        (DESPAIR, 4, 4, True), (SHIELD, 1, 2, True), (INTANGIBLE, 1, 1, True)]
    ambiguous = set_progress([DESPAIR] * 3 + [INTANGIBLE, SHIELD, WILL])  # three sets lack one piece
    assert not any(active for _sid, _worn, _needed, active in ambiguous)


def _board(checks=True):
    combos = []
    model = QStandardItemModel()
    for uid, name in enumerate(("-", "Sylvia", "Brita", "Kumar", "Morris")):
        item = QStandardItem(f"{name} (Dark) · Lv40 · {200 + uid} SPD")
        for role, value in ((Qt.UserRole, uid), (units.NAME_ROLE, name), (units.SPD_ROLE, 200 + uid), (units.ELEMENT_ROLE, "Dark")):
            item.setData(value, role)
        model.appendRow(item)
    for _ in range(4):
        row = [_UnitSearchComboBox() for _ in range(3)]
        for cmb in row:
            cmb.set_source_model(model)
            cmb.clear_selection()
        combos.append(row)
    switches = [ToggleSwitch() for _ in range(4)] if checks else []
    for chk in switches:
        chk.setChecked(True)
    names = {1: "Sylvia", 2: "Brita", 3: "Kumar", 4: "Morris"}
    return DefBoard(combos, switches, lead_fn=lambda uid: f"Lead {uid}", twin_key=lambda uid: uid, name_fn=names.get)


def _visible(board):
    return [card.number for card in board.cards if not card.isHidden()]


def test_def_board_folds_empty_defs_and_flags_twins(app):
    board = _board()
    assert _visible(board) == [1] and not board.add_tile.isHidden()  # an empty builder starts with one def
    first, second = board.cards[0], board.cards[1]
    first.combos[0].setCurrentIndex(1)
    assert first.combos[0].lineEdit().text() == "Sylvia" and first.slots[0].speed.text() == "201 SPD"
    assert first.lead.text() == "Lead 1"

    board.add_tile.click()
    assert _visible(board) == [1, 2]
    second.combos[2].setCurrentIndex(1)
    assert second.twin.text() and not second.twin.isHidden() and first.twin.isHidden()

    first.check.setChecked(False)
    assert not first.is_active() and not first.paused.isHidden()
    first.remove_button.click()
    assert _visible(board) == [2] and first.unit_ids() == [] and second.twin.isHidden()


def test_rune_star_shows_the_values_of_the_slot_under_the_mouse(app, tmp_path):
    star = RuneStar(tmp_path, {2: _spd_rune(1, 42)}, 232)
    slots = [QPoint(star.width() * x // 232, star.height() * y // 248) for x, y in _STAR_SLOTS]
    assert [star.slot_at(pos) for pos in slots] == [1, 2, 3, 4, 5, 6]
    assert "42" in star.tooltip_at(slots[1])
    assert star.tooltip_at(slots[0]) == tr("artifact.no_rune")
    assert star.tooltip_at(star.rect().center()) == ""


def test_clicking_a_rune_keeps_details_open_until_dismissed(app, tmp_path):
    star = RuneStar(tmp_path, {2: _spd_rune(1, 42)}, 232)
    star.show()
    app.processEvents()
    pos = QPoint(*_STAR_SLOTS[1])
    QTest.mouseClick(star, Qt.LeftButton, pos=pos)
    details = star.findChild(QLabel, "runeDetails")
    assert details.isVisible() and "+42" in details.text()
    image = details.grab().toImage()
    assert image.pixelColor(image.width() // 2, image.height() // 2).alpha() == 255

    QTest.mouseMove(star, star.rect().center())
    QTest.mouseClick(details, Qt.LeftButton, pos=details.rect().center())
    assert details.isVisible()
    QTest.mouseClick(details, Qt.LeftButton, pos=QPoint(-5, -5))
    assert not details.isVisible()

    QTest.mouseClick(star, Qt.LeftButton, pos=pos)
    assert details.isVisible()
    QTest.keyClick(details, Qt.Key_Escape)
    assert not details.isVisible()
    star.close()


def test_equipment_tooltips_show_rolls_as_dots_and_the_reached_relic_bonus(app):
    artifact = Artifact(1, 0, 1, 1, 2, 5, 15, 4, (100, 1500), [[300, 18, 3, 0, 0], [305, 6, 0, 1, 0]])
    html = _artifact_rich_tooltip(artifact)
    assert "HP +1500" in html and tr("overview.quality_hero") in html
    assert "Damage Dealt on Fire <b>+18%</b>" in html and "<b>-6%</b> ◆" in html  # ◆ = converted effect
    assert html.count("●") == 3
    resolute = Relic(1, 100, 11, 6, 20000, 1, level=8, durability=1)  # less damage taken per 20.000 HP
    html = _relic_tooltip(resolute, {"HP": 45000})
    assert "<b>-2%</b>" in html and "●○○" in html


class _Db(SimpleNamespace):
    def __init__(self):
        info = {30001: ("Ciri", 5), 30002: ("Brita", 4), 30003: ("Sylvia", 5)}
        super().__init__(
            infos={mid: MonsterInfo(mid, name, "Water", "", "", natural_stars=stars, awaken_level=1, skills=(7, 8))
                   for mid, (name, stars) in info.items()},
            skill_max_levels={7: 5, 8: 1}, skill_icons={}, skill_slots={7: 1, 8: 2}, skill_names={7: "Slash"},
            skill_descriptions={}, skill_upgrade_lines={7: ("Damage +5%", "Damage +10%")},
        )

    def get(self, mid):
        return self.infos.get(mid)

    def form_variants_for(self, _mid):
        return []

    def icon_path_for(self, _mid):
        return ""


def test_collection_groups_by_stars_and_the_sheet_follows_the_game_mode(app, tmp_path):
    account, db = _account(), _Db()
    page = MonsterCollectionWidget()
    page.set_context(account, db, tmp_path)
    assert [[t.name for t in tiles] for _head, tiles in page._grid._groups] == [["Ciri", "Sylvia"], ["Brita"]]
    page._sort.setCurrentIndex(page._sort.findData("name"))
    assert [[t.name for t in tiles] for head, tiles in page._grid._groups if head is None] == [["Brita", "Ciri", "Sylvia"]]

    sheet = MonsterDetailDialog(db.infos[30001], account.units_by_id[1], account, db, tmp_path)
    speed = sheet._tiles[3]._total
    assert speed.text() == "110" and list(sheet._star._runes) == [2]
    sheet._mode.setCurrentIndex(sheet._mode.findData("siege"))
    assert speed.text() == "142" and sheet._star._runes[2].rune_id == 2
    assert sheet._skill_forms() == [[(7, 1), (8, 1)]]


def test_off_team_card_names_the_lead_that_counts_for_the_content(app, monkeypatch):
    monkeypatch.setattr(optimizer_context, "lead_text", lambda lead: f"{lead.stat} {lead.amount}")
    combos = _board().cards[0].combos
    card = DefCard(0, combos, None, vertical=False)
    leads = {30001: SimpleNamespace(area="Arena", stat="SPD%", amount=24), 30002: SimpleNamespace(area="Guild", stat="SPD%", amount=33)}
    window = SimpleNamespace(
        account=_account(), off_team=card, off_pool_mode="arena", off_optimizer_leader_uid=0,
        monster_db=SimpleNamespace(leader_skill_for=leads.get),
    )
    combos[0].setCurrentIndex(1)
    combos[1].setCurrentIndex(2)
    off.refresh_team(window)
    assert card.lead.text() == "SPD% 24" and not card.lead.isHidden() and card.title.text() == tr("label.team")
    window.off_pool_mode = "siege"
    off.refresh_team(window)
    assert card.lead.isHidden()  # an arena lead does nothing in siege
    window.off_optimizer_leader_uid = 2
    off.refresh_team(window)
    assert card.lead.text() == "SPD% 33"


@pytest.mark.skipif(not (_ASSETS / "runes" / "star").exists(), reason="the graphics are not part of the repository")
def test_rune_icon_turns_with_the_slot(app):
    """The stone on the cards points to where the rune sits in the star."""
    def outline(slot):
        image = rune_icon(replace(_spd_rune(1, 42), slot_no=slot)).pixmap(80, 80).toImage()
        opaque = [(x, y) for x in range(80) for y in range(80) if image.pixelColor(x, y).alpha() > 128]
        return max(x for x, _ in opaque) - min(x for x, _ in opaque), max(y for _, y in opaque) - min(y for _, y in opaque), image

    shapes = {slot: outline(slot) for slot in range(1, 7)}
    assert all(shapes[slot][1] > shapes[slot][0] for slot in (1, 4))  # top and bottom stand upright
    assert all(shapes[slot][0] > shapes[slot][1] for slot in (2, 3, 5, 6))
    images = [image for _w, _h, image in shapes.values()]
    assert all(a != b for i, a in enumerate(images) for b in images[i + 1:])
