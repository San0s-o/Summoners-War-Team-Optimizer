"""German translations (default language)."""

STRINGS: dict[str, str] = {
    # -- Main Window ---------------------------------------------
    "main.title": "SW Team Optimizer",
    "main.import_btn": "JSON importieren",
    "main.no_import": "Kein Import geladen.",
    "main.swex_source": "SWEX-Plugin",
    "main.swex_invalid": "Die Datei enthält keinen gültigen SWEX-Account-Export.",
    "main.swex_imported": "Account vom SWEX-Plugin übernommen.",
    "main.swex_import_failed": "SWEX-Import fehlgeschlagen: {detail}",
    "settings.btn_check_catalog": "Prüfen",
    "settings.catalog_title": "Monster- und Skilldaten",
    "settings.catalog_idle": "Spielkatalog wird nach dem Start automatisch geprüft.",
    "settings.catalog_checking": "Monster- und Skilldaten werden geprüft …",
    "settings.catalog_skipped": "Die automatische Prüfung läuft höchstens einmal täglich.",
    "settings.catalog_current": "Die Monster- und Skilldaten sind aktuell.",
    "settings.catalog_updated": "Neue Monster- und Skilldaten sind ab dem nächsten App-Start verfügbar.",
    "settings.catalog_unavailable": "Der Spielkatalog ist derzeit nicht abrufbar. Die vorhandenen Daten bleiben verfügbar.",
    "overview.empty": "Importiere einen SWEX-Export im JSON-Format. Danach siehst du deine Monstersammlung, Runenwerte und Artefakte.",
    "main.import_label": "Import: {source}",
    "main.import_failed": "Import fehlgeschlagen",
    "main.file_dialog_title": "Summoners War JSON auswählen",
    "main.file_dialog_filter": "JSON (*.json);;Alle Dateien (*.*)",
    "main.search_placeholder": "Monster suchen…",
    "main.snapshot_title": "Snapshot laden",
    "main.snapshot_failed": "Snapshot konnte nicht geladen werden:\n{exc}",
    "main.source_unknown": "Originalname unbekannt",
    "main.import_outdated_title": "Import veraltet",
    "main.import_outdated_msg": "Der aktuelle Import \"{source}\" ist vom {date} und somit älter als 1 Monat.\n\nBitte importiere eine aktuelle JSON-Datei, damit die Daten auf dem neuesten Stand sind.",

    # -- Tabs (Gruppen-Tabs) -------------------------------------
    "tab.overview": "Übersicht",
    "tab.monster_collection": "Monstersammlung",
    "tab.siege_group": "Siege",
    "tab.wgb_group": "World Guild Battle",
    "tab.rta_group": "RTA",
    "tab.rune_optimization": "Runen && Artefakte",
    # -- Sub-Tabs (innerhalb Gruppen) ----------------------------
    "tab.subtab_current": "Aktuell",
    "tab.subtab_builder": "Builder",
    "tab.subtab_saved": "Gespeichert",
    "rune_opt.subtab_runes": "Runen",
    "rune_opt.subtab_artifacts": "Artefakte",
    "rune_opt.subtab_relics": "Relikte",
    "rune_opt.subtab_gem_suggestions": "Gem Vorschläge",
    # -- Alte Tab-Keys (für Kompatibilität) ----------------------
    "tab.siege_current": "Siege Verteidigungen (aktuell)",
    "tab.rta_current": "RTA (aktuell)",
    "tab.siege_builder": "Siege Builder (Custom)",
    "tab.siege_saved": "Siege Optimierungen (gespeichert)",
    "tab.wgb_builder": "WGB Builder (Custom)",
    "tab.wgb_saved": "WGB Optimierungen (gespeichert)",
    "tab.rta_builder": "RTA Builder (Custom)",
    "tab.rta_saved": "RTA Optimierungen (gespeichert)",

    # -- Buttons -------------------------------------------------
    "btn.add": "Hinzufügen",
    "btn.remove": "Entfernen",
    "btn.close": "Schließen",
    "btn.cancel": "Abbrechen",
    "btn.save": "Speichern",
    "btn.saved": "Gespeichert",
    "btn.delete": "Löschen",
    "btn.yes": "Ja",
    "btn.no": "Nein",
    "btn.validate": "Prüfen",
    "btn.validate_pools": "Teams prüfen",
    "btn.builds": "Build-Einstellungen",
    "btn.optimize": "Optimieren",
    "btn.activate": "Aktivieren",
    "btn.quit": "Beenden",
    "btn.later": "Später",
    "btn.release_page": "Release-Seite",
    "btn.install_update": "Update",
    "btn.new_team": "Neues Team",
    "btn.edit_team": "Team bearbeiten",
    "btn.delete_team": "Team löschen",
    "btn.optimize_team": "Team optimieren",
    "btn.take_siege": "Aktuelle Siege-Defs übernehmen",
    "btn.take_rta": "Aktuelle RTA-Monster übernehmen",
    "btn.restore_saved_preset": "Gespeichertes Preset laden",

    # -- Labels --------------------------------------------------
    "label.passes": "Durchläufe",
    "label.workers": "Kerne",
    "order.turn_hint": "Zugreihenfolge: 1 zieht zuerst. Zeilen ziehen oder mit ▲▼ verschieben.",
    "order.turn_badge": "Zug-Position im Team",
    "order.move_up": "Früher ziehen",
    "order.move_down": "Später ziehen",
    "order.status_tick_missing": "Tick fehlt",
    "order.status_lead_missing": "Lead fehlt",
    "order.lead_none": "kein Lead",
    "order.lead_tip": "Welches Monster führt das Team? Arena-Leads zählen nur in Arena-Inhalten, Gilden-Leads nur in Belagerung und WGB.",
    "order.status_tick_lead_missing": "Tick+Lead fehlt",
    "label.mode": "Modus",
    "profile.smart": "Smart",
    "profile.fast": "Schnell",
    "profile.balanced": "Ausgewogen",
    "profile.manual": "Manuell (CPU)",
    "profile.maximum": "Maximum",
    "label.saved_opt": "Gespeicherte Optimierung:",
    "label.team": "Team",
    "label.team_name": "Team-Name",
    "label.units": "Monster",
    "label.defense": "Def {n}",
    "builder.lead": "Lead {value}",
    "builder.lead_value": "{stat} +{n} %",
    "builder.also_in": "{name} auch in Def {n}",
    "builder.pick": "Monster wählen",
    "builder.paused": "pausiert",
    "builder.add": "Def hinzufügen",
    "builder.add_free": "noch {n} von {total} frei",
    "builder.selected_one": "1 Def ausgewählt · {m} Monster",
    "builder.selected": "{n} Defs ausgewählt · {m} Monster",
    "builder.optimize_one": "1 Def optimieren",
    "builder.optimize": "{n} Defs optimieren",
    "label.offense": "Offense {n}",
    "label.active": "Aktiv",
    "label.import_account_first": "Importiere zuerst ein Konto.",
    "label.no_teams": "Keine Teams definiert.",
    "label.no_team_selected": "Kein Team ausgewählt.",
    "label.no_units": "Keine Monster.",
    "label.error": "Fehler",
    "label.spd_tick_short": "Tick",
    "label.effect_spd_buff": "SPD+",
    "label.effect_atb_boost": "ATB",

    # -- Tooltips ------------------------------------------------
    "tooltip.load_current_runes": "Übernimmt die aktuell angelegten Runen-Sets und Mainstats für alle Monster.",
    "tooltip.load_current_runes_unit": "Übernimmt die aktuell angelegten Runen-Sets und Mainstats für dieses Monster.",
    "tooltip.restore_saved_preset": "Stellt die beim Öffnen gespeicherten Build-Einstellungen wieder her.",
    "tooltip.load_community_trends": "Lädt Community-Build-Trends (Sets/Mainstats/Artefakte) für dieses Monster.",
    "tooltip.load_community_trends_all": "Lädt Community-Build-Trends (Sets/Mainstats/Artefakte) für alle Monster.",
    "tooltip.set_multi": "Mehrfachauswahl. Nach erster Auswahl nur gleich große Sets (2er/4er).",
    "tooltip.set3": "Nur aktiv, wenn Set 1 und Set 2 jeweils 2er-Sets sind.",
    "tooltip.art_attr_focus": "Attribut-Artefakt: HP/ATK/DEF (Mehrfachauswahl, leer = beliebig).",
    "tooltip.art_type_focus": "Typ-Artefakt: HP/ATK/DEF (Mehrfachauswahl, leer = beliebig).",
    "tooltip.art_sub": "{kind}-Artefakt: Substat wählen (leer = beliebig).",
    "tooltip.passes": "Anzahl Optimizer-Durchläufe (1 = nur ein Durchlauf).",
    "tooltip.workers": "Anzahl CPU-Kerne/Threads für den Solver (max. 90% der verfügbaren Kerne).",
    "tooltip.spd_tick": "Optionaler SPD-Tick pro Monster. Erzwingt den passenden SPD-Breakpoint.",
    "tooltip.effect_spd_buff": "Wenn aktiv, wird nach diesem Zug ein SPD-Buff berücksichtigt.",
    "tooltip.effect_atb_boost": "Wenn aktiv, wird ein ATB-Push in % berücksichtigt.",
    "tooltip.team_slot_leader": "In Siege/WGB bestimmt das Monster in Slot 1 den Leader Skill des Teams.",
    "tooltip.siege_optimize_check": "An: Diese Def wird optimiert. Aus: Sie bleibt, wie sie ist.",
    "tooltip.clear_slot": "Diesen Slot leeren",
    "tooltip.clear_defense": "Gesamte Verteidigung leeren",
    "tooltip.clear_team": "Ganzes Team leeren",
    "tooltip.builds": "Build-Presets bearbeiten (Runen-Sets, Mainstats, Substats)",
    "tooltip.siege_block_excluded": "Runen und Artefakte von Monstern in pausierten Defs bleiben, wo sie sind, und stehen dem Optimizer nicht zur Verfügung.",
    "chk.siege_block_excluded": "Ausrüstung pausierter Defs sperren",
    "tooltip.optimize_order_priority": (
        "Drag & Drop Reihenfolge = Optimierungsreihenfolge. "
        "Bei Fast/Balanced besonders wichtig, weil vordere Monster zuerst "
        "aus dem gemeinsamen Runen-/Artefaktpool wählen."
    ),

    # -- Group Boxes ---------------------------------------------
    "group.opt_order": "Optimierungsreihenfolge (Drag & Drop)",
    "group.turn_order": "Turn Order pro Team (Drag & Drop)",
    "group.rta_select": "RTA-Zugreihenfolge (bis zu 25 Monster, per Drag & Drop)",
    "group.build_runes": "Runen",
    "group.build_stat_targets": "Stat-Vorgaben",
    "build.stat_targets_hint": "Min = Gesamtwert im Monsterprofil (Basis + Runen + Artefakte + Relikt, ohne Leader-Skill und Totem). Priorität gewichtet den Stat im Optimierer (0 = egal, 0.5 = normal, 1 = doppelt).",
    "build.nav_teams": "Nach Team",
    "build.nav_priority": "Runen-Priorität",
    "build.priority_n": "Runen-Priorität {n}",
    "build.turn": "Zug {n}",
    "build.tick": "SPD-Tick",
    "build.no_tick": "kein Tick",
    "build.no_min": "kein Min",
    "build.stat_targets_short": "Mindestwert und Wichtigkeit",
    "build.stat_targets_damage": "Mindestwert, Runen nach Schaden",
    "build.role_speed": "Tempo",
    "build.role_filled": "ATB-Füllung",
    "build.role_damage": "Schaden",
    "build.role_survival": "Überleben",
    "build.role_opener": "First Turn",
    "build.role_support": "Support",
    "build.role_tank_fast": "Tanky + schnell",
    "build.role_tank_damage": "Tanky + Schaden",
    "build.role_auto": "Automatisch",
    "build.role": "Rolle",
    "build.role_choice_tip": "Was der Optimierer aus dem Monster macht.<br>Automatisch: richtet sich nach Boosts und Monstertyp.",
    "build.skill": "Schadens-Skill",
    "build.skill_tip": "Nach diesem Skill sucht der Optimierer den Schaden.<br>Automatisch: der stärkste Skill des Monsters.",
    "build.role_fast_enough_damage": "Schaden",
    "build.role_tip_speed": "Wird möglichst schnell gebaut.",
    "build.role_tip_filled": "Zieht durch die volle ATB-Füllung, eigenes Tempo hat keinen Vorrang.",
    "build.role_tip_damage": "Schadens-Stats des Skills, CR und CD zählen doppelt, solange du nichts anderes einstellst.",
    "build.role_tip_damage_only": "Runen zählen nur nach erwartetem Schaden des Skills (CR bis 100 %). SPD-Tick und Stat-Prioritäten gelten hier nicht.",
    "build.role_tip_survival": "HP, DEF und RES zählen doppelt, solange du nichts anderes einstellst.",
    "build.role_tip_tank_fast": "HP, DEF und SPD zählen doppelt, solange du nichts anderes einstellst.",
    "build.role_tip_tank_damage": "HP, DEF, die Schadens-Stats des Skills, CR und CD zählen doppelt, solange du nichts anderes einstellst.",
    "build.role_tip_opener": "Wird so schnell wie möglich gebaut und zieht zuerst.",
    "build.role_tip_support": "Zieht nach dem Boost noch vor dem Gegner. Mehr Tempo hat keinen Vorrang, danach zählen die besten Runen.",
    "build.role_tip_fast_enough_damage": "Zieht nach dem Boost noch vor dem Gegner. Darüber hinaus zählt nur der erwartete Schaden des Skills (CR bis 100 %). SPD-Tick und Stat-Prioritäten gelten hier nicht.",
    "build.weight_0": "egal",
    "build.weight_1": "niedrig",
    "build.weight_2": "normal",
    "build.weight_3": "hoch",
    "build.weight_4": "sehr hoch",
    "tooltip.load_template": "Lädt deine gespeicherte Vorlage für dieses Monster (Runen und Artefakte).",
    "tooltip.load_template_missing": "Für dieses Monster ist noch keine Vorlage gespeichert.",
    "tooltip.load_template_all": "Lädt die gespeicherten Vorlagen für alle Monster.",
    "tooltip.save_template": "Merkt sich Sets, Mainstats und Artefakte als Vorlage für dieses Monster.",
    "build.load": "Vorlage laden",
    "build.save": "Als Vorlage speichern",
    "build.community": "Community-Trend",
    "build.current": "Aktuelle Runen",
    "build.for_all": "Für alle Monster",
    "build.col_base": "Basis",
    "build.use_current": "Klicken übernimmt den aktuellen Wert als Mindestwert.",
    "build.sub1": "Sub 1",
    "build.sub2": "Sub 2",
    "build.slot": "Slot {n}",
    "build.flat_main": "Flacher Wert (selten sinnvoll)",
    "group.build_rune_sets": "Runen-Sets",
    "group.build_mainstats": "Mainstats",
    "group.build_artifacts": "Artefakte",
    "tooltip.stat_weights": "Gibt an, wie wichtig ein Stat für den Optimierer-Score ist (0.0 = ignorieren, 1.0 = volles Gewicht). Beeinflusst nicht die Mindestwert-Constraints.",

    # -- Table Headers -------------------------------------------
    "header.monster": "Monster",
    "header.set1": "Set 1",
    "header.set2": "Set 2",
    "header.set3": "Set 3",
    "header.base": "Basis",
    "header.runes": "Runen",
    "header.totem": "Totem",
    "header.team_sets": "Team-Sets",
    "header.leader": "Leader",
    "header.total": "Gesamt",
    "header.value": "Wert",
    "header.before": "Vorher",
    "header.after": "Nachher",
    "rune_opt.col.symbol": "Rune",
    "rune_opt.col.set": "Set",
    "rune_opt.col.quality": "Qualität / Ancient",
    "rune_opt.col.slot": "Slot",
    "rune_opt.col.upgrade": "+",
    "rune_opt.col.substats": "Substats",
    "rune_opt.col.gem_grind": "Gem/Grind",
    "rune_opt.col.monster": "Monster",
    "rune_opt.col.current_eff": "Aktuelle Eff.",
    "rune_opt.col.hero_max_eff": "Max. Eff. (Hero)",
    "rune_opt.col.legend_max_eff": "Max. Eff. (Legend)",
    "rune_opt.col.hero_potential": "Potenzial (Hero)",
    "rune_opt.col.legend_potential": "Potenzial (Legend)",
    "rune_opt.col.stock_max_eff": "Max. Eff. (Lager)",
    "rune_opt.col.stock_potential": "Potenzial (Lager)",
    "rune_opt.quality_ancient": "{quality} (Ancient)",
    "rune_opt.filter_reset": "Zurücksetzen",
    "rune_opt.filter_inventory": "Nur Inventar",
    "rune_opt.filter_all": "Alle ab +12",
    "rune_opt.filter_stock": "Jetzt verbesserbar",
    "rune_opt.filter_stock_tip": "Zeigt, welche Gems und Grinds du dafür schon im Lager hast.<br>Runen auf Monstern mit 6★ Level 40 kommen zuerst, jeder Stein wird nur einmal verplant.",
    "rune_opt.filter_low": "Unter +12",
    "rune_opt.filter_low_tip": "Vergleicht jede Rune unter +12 mit den Runen gleichen Sets, Slots<br>und Hauptwerts, die deine Monster mit 6★ Level 40 tragen.",
    "rune_opt.check_raise": "Hochziehen",
    "rune_opt.check_raise_tip": "Wird im Schnitt besser als deine schwächste getragene.",
    "rune_opt.check_test": "Testen",
    "rune_opt.check_test_tip": "Lohnt sich nur mit guten Rolls oder kann viel SPD bekommen.",
    "rune_opt.check_sell": "Verkaufen",
    "rune_opt.check_sell_tip": "Reicht selbst im besten Fall nicht.",
    "rune_opt.check_keep": "Behalten",
    "rune_opt.check_keep_tip": "Reicht nicht, ist aber gesperrt oder auf einem Monster mit 6★ Level 40.",
    "rune_opt.check_line": "Ø {average}%, schwächste {weakest}%",
    "rune_opt.check_line_alone": "Ø {average}%, sonst keine",
    "rune_opt.search_placeholder": "Set, Stat, Monster suchen…",
    "rune_opt.hint_no_import": "Bitte zuerst einen Import laden.",
    "rune_opt.hint_no_rows": "Keine Runen ab +12 gefunden.",
    "rune_opt.hint_no_low_rows": "Keine Runen unter +12 gefunden.",
    "rune_opt.count_filtered": "{shown} / {total} Runen",
    "rune_opt.sort_label": "Sortieren:",
    "rune_opt.card_max": "max {v}%",
    "rune_opt.card_max_hero": "Hero max {v}%",
    "rune_opt.card_max_stock": "Lager max {v}%",
    "rune_opt.plan_gem": "Gem {v}",
    "rune_opt.plan_grind": "Grind +{v}",

    # -- Gem Vorschläge ------------------------------------------
    "gem_sug.account_pattern": "Account Gem-Muster ({total} Gems insgesamt): {stats}",
    "gem_sug.account_pattern_none": "Noch keine Gems im Account gefunden.",
    "gem_sug.count_filtered": "Gem-Vorschläge: {shown} / {total}",
    "gem_sug.hint_no_rows": "Keine Runen ab +12 ohne Gem gefunden.",
    "gem_sug.hint_no_filter_rows": "Keine Runen für den gewählten Filter gefunden.",
    "gem_sug.col.swap": "Gem-Tausch",
    "gem_sug.col.account_freq": "Häufigkeit",
    "gem_sug.col.inventory": "Gems vorrätig",
    "gem_sug.col.mainstat": "Mainstat",
    "gem_sug.col.swap_only": "Nur Gem",
    "gem_sug.col.hero_grind": "Hero Grind",
    "gem_sug.col.legend_grind": "Legend Grind",
    "gem_sug.col.hero_eff_after": "Eff. nach Gem (Hero)",
    "gem_sug.col.legend_eff_after": "Eff. nach Gem (Legend)",
    "gem_sug.col.hero_gain": "Plus (Hero)",
    "gem_sug.col.legend_gain": "Plus (Legend)",
    "gem_sug.filter_avail_label": "Gem Bestand:",
    "gem_sug.filter_avail_have": "Vorhanden (≥1×)",
    "gem_sug.filter_avail_missing": "Nicht vorhanden (0×)",
    "gem_sug.inventory_unknown": "n/v",
    "gem_sug.inventory_none": "0×",
    "gem_sug.inventory_tooltip": (
        "Gem Bestand aus dem JSON-Import (craft_stuff). "
        "n/v = nicht im Export enthalten. "
        "Hinweis: Die IDs können je nach Spielversion abweichen."
    ),

    # -- Artefakt-Übersicht --------------------------------------
    "art_opt.col.type": "Typ",
    "art_opt.col.quality": "Qualität",
    "art_opt.col.level": "Level",
    "art_opt.col.slot": "Slot",
    "art_opt.col.mainstat": "Mainstat",
    "art_opt.col.substats": "Substats",
    "art_opt.col.monster": "Monster",
    "art_opt.col.efficiency": "Effizienz",
    "art_opt.col.max_eff": "Max. Effizienz",
    "art_opt.col.potential": "Potenzial",
    "art_opt.plan_convert": "Umwandeln",
    "ui.sort_descending": "Absteigend",
    "ui.sort_ascending": "Aufsteigend",
    "art_opt.filter_reset": "Zurücksetzen",
    "art_opt.search_placeholder": "Rang, Mainstat, Monster suchen…",
    "art_opt.kind": "Art",
    "art_opt.type_attribute": "Attribut",
    "art_opt.type_type": "Typ",
    "art_opt.hint_no_import": "Bitte zuerst einen Import laden.",
    "art_opt.hint_no_rows": "Keine Artefakte gefunden.",
    "art_opt.hint_no_filter_rows": "Keine Artefakte für den gewählten Filter gefunden.",
    "art_opt.count_filtered": "Artefakte: {shown} / {total}",
    "art_opt.center.fire": "Feuer",
    "art_opt.center.water": "Wasser",
    "art_opt.center.wind": "Wind",
    "art_opt.center.light": "Licht",
    "art_opt.center.dark": "Dunkel",
    "art_opt.center.attack": "Angriff",
    "art_opt.center.defense": "Verteidigung",
    "art_opt.center.hp": "HP",
    "art_opt.center.support": "Support",

    # -- Relic Übersicht -----------------------------------------
    "relic_opt.col.id": "ID",
    "relic_opt.col.main_property": "Haupteigenschaft",
    "relic_opt.col.unique_property": "Einzigartige Eigenschaft",
    "relic_opt.col.level": "Level",
    "relic_opt.col.durability": "Haltbarkeit",
    "relic_opt.col.rank": "Rang",
    "relic_opt.col.engraved": "Graviert",
    "relic_opt.filter_reset": "Zurücksetzen",
    "relic_opt.search_placeholder": "Suche Haupteigenschaft, Eigenschaft, Monster…",
    "relic_opt.hint_no_import": "Bitte zuerst einen Account importieren.",
    "relic_opt.hint_no_rows": "Keine Relikte gefunden.",
    "relic_opt.hint_no_filter_rows": "Keine Relikte für diesen Filter.",
    "relic_opt.count": "Relikte: {n}",
    "relic_opt.count_filtered": "Relikte: {shown} / {total}",
    "relic_opt.main.atk": "ATK%",
    "relic_opt.main.def": "DEF%",
    "relic_opt.main.hp": "HP%",
    "relic_opt.main.unknown": "Unbekannt",
    "relic_opt.group.conquest": "Conquest",
    "relic_opt.group.resolute": "Resolute",
    "relic_opt.group.valiant": "Valiant",
    "relic_opt.group.timeless": "Timeless",
    "relic_opt.group.primal": "Primal",
    "relic_opt.group.restore": "Restore",
    "relic_opt.dep.atk": "ATK",
    "relic_opt.dep.def": "DEF",
    "relic_opt.dep.hp": "MAX HP",
    "relic_opt.dep.spd": "SPD",
    "relic_opt.dep.unknown": "Wert",
    "relic_opt.unique.conquest": "Verursachter Schaden +{amount}% je {n} {dep}",
    "relic_opt.unique.resolute": "Erlittener Schaden -{amount}% je {n} {dep}",
    "relic_opt.unique.valiant": "ATK +{amount}% je {n} {dep}",
    "relic_opt.unique.timeless": "DEF +{amount}% je {n} {dep}",
    "relic_opt.unique.primal": "MAX HP +{amount}% je {n} {dep}",
    "relic_opt.unique.restore": "Heilung/Schild +{amount}% je {n} MAX HP",
    "relic_opt.durability_fmt": "{cur}/3",
    "relic_opt.engraved_fmt": "{n} Monster",

    # -- Status / Validation -------------------------------------
    "status.siege_ready": "Porträt anklicken, um ein Monster zu wählen.",
    "status.wgb_ready": "Porträt anklicken, um ein Monster zu wählen.",
    "status.siege_taken": "Aktuelle Defs übernommen. Bitte prüfen.",
    "status.rta_taken": "{count} aktive RTA-Monster übernommen.",
    "status.pass_progress": "{prefix}: Durchlauf {current}/{total}…",
    "status.community_trends_loaded": "Community-Builds geladen: {count} Monster.",
    "status.community_trends_none": "Keine Community-Builds für diese Auswahl.",
    "status.community_trends_disabled": "Community-Builds sind deaktiviert.",
    "status.pref_runes_saved": "Bevorzugte Runen gespeichert für {name}.",
    "status.pref_artifacts_saved": "Bevorzugte Artefakte gespeichert für {name}.",

    # -- Validation Messages -------------------------------------
    "val.incomplete_team": "{label}: Team {team} ist unvollständig ({have}/{need}).",
    "val.duplicate_in_team": "{label}: Team {team} enthält '{name}' doppelt.",
    "val.no_teams": "{label}: Keine Teams ausgewählt.",
    "val.ok": "{label}: OK ({count} Monster).",
    "val.no_account": "Kein Account geladen.",
    "val.duplicate_monster_wgb": "Monster '{name}' kommt mehrfach vor (WGB erlaubt jedes Monster nur 1x).",
    "val.title_siege": "Siege-Prüfung",
    "val.title_siege_ok": "Siege-Prüfung OK",
    "val.title_wgb": "WGB-Prüfung",
    "val.title_wgb_ok": "WGB-Prüfung OK",
    "val.title_rta": "RTA-Prüfung",
    "val.title_rta_ok": "RTA-Prüfung OK",
    "val.set_invalid": "Ungültige Set-Kombi für {unit}: keine der Set-Optionen passt in 6 Slots.",

    # -- Dialog Messages -----------------------------------------
    "dlg.team_needs_units_title": "Team braucht Monster",
    "dlg.team_needs_units": "Bitte füge mindestens ein Monster hinzu.",
    "dlg.load_import_first": "Bitte zuerst einen Import laden.",
    "dlg.load_import_and_team": "Bitte zuerst einen Import laden und ein Team auswählen.",
    "dlg.validate_first": "Bitte zuerst prüfen.\n\n{msg}",
    "dlg.select_monsters_first": "Bitte erst Monster auswählen.",
    "dlg.duplicates_found": "Doppelte Monster gefunden. Bitte zuerst prüfen.",
    "dlg.max_15_rta": "Maximal 25 Monster erlaubt.",
    "dlg.delete_confirm": "'{name}' wirklich löschen?",
    "dlg.builds_saved_title": "Gespeichert",
    "dlg.builds_saved": "Gespeichert in {path}",
    "dlg.select_left": "Bitte links ein Monster auswählen.",
    "dlg.no_result": "Kein Ergebnis gefunden.",
    "build.community_status_disabled": "Community-Builds: deaktiviert (Einstellungen).",
    "build.community_status_not_loaded": "Community-Builds: noch nicht geladen.",
    "build.community_status_none": "Community-Builds: keine Daten.",
    "build.community_status_active": "Community-Trend ({samples} Builds, Sicherheit {confidence}%) · Vorschläge sind violett.",
    "build.game_stat_suggestion": "Vorschläge mit Daten aus der Spielstatistik · violett markiert.",
    "build.community_status_saved": "Eigene Vorgaben gespeichert.",

    # -- Optimization result display -----------------------------
    "result.title_team": "Team-Optimierung: {name}",
    "result.title_siege": "Optimizer",
    "result.title_wgb": "WGB Optimizer",
    "result.title_rta": "RTA Optimizer",
    "result.opt_running": "{mode}-Optimierung läuft",
    "result.run_details": "Laufdetails",
    "card.eff": "Eff.",
    "card.eff_average": "Ø Eff.",
    "card.turn_order": "Zugfolge",
    "card.set_incomplete": "Set nicht vollständig, kein Bonus",
    "card.fold": "Zuklappen",
    "card.unfold": "Alle Details zeigen",
    "card.fold_all": "Alle zuklappen",
    "card.unfold_all": "Alle aufklappen",
    "card.battle_values": "Werte im Kampf (mit Lead)",
    "card.battle_values_tip": "Rechnet Leader-Skill, SPD-Turm und den Relikt-Effekt zu Kampfbeginn mit ein. Aus: die Werte aus dem Monsterprofil.",
    "card.worn_now": "Jetzt angelegt: {value}",
    "card.lead_off": "Zählt in den gezeigten Werten gerade nicht mit.",
    "card.stats_with_lead": "Im Kampf",
    "card.relic": "Relikt",
    "card.relic_name": "+{level} {group}-Relikt",
    "card.no_relic": "Kein Relikt graviert",
    "card.leader": "Sein Leader-Skill gilt für dieses Team.",
    "card.relic_battle_start": "Zu Kampfbeginn",
    "card.bonus": "Bonus",
    "card.sub_line": "{mains}  ·  Ø Eff. {eff}",
    "card.stats_breakdown": "Basis + Boni",
    "card.stats_switch": "Wertedarstellung wechseln: Gesamt (wie im Profil) · Im Kampf (mit Lead, SPD-Turm und Relikt-Effekt zu Kampfbeginn) · Basis + Boni",
    "card.rune_slot": "Runenplatz {slot}",
    "card.import_account": "Importiere deinen Account, um die Aufstellungen anzuzeigen.",
    "card.no_current_team": "Der Import enthält keine Siege-Verteidigungen.",
    "card.no_rta_team": "Der Import enthält keine ausgerüsteten RTA-Monster.",
    "card.no_saved_result": "Für diesen Modus sind noch keine Optimierungen gespeichert.",
    "tab.off_optimizer": "Off-Optimierer",
    "off.title": "Off-Optimierer",
    "off.builds_title": "Build-Einstellungen · Off-Optimierer",
    "off.ready": "Bereit. Monster wählen → Build-Einstellungen → Optimieren.",
    "off.group_arena": "ARENA",
    "off.group_guild": "GILDE",
    "off.content_arena_off": "Arena Offense",
    "off.content_arena_def": "Arena Defense",
    "off.content_server_def": "Interserver-Arena",
    "off.content_siege_off": "Siege Offense",
    "off.content_siege_def": "Siege Defense",
    "off.content_wgb_off": "WGB Offense",
    "off.teams": "{n} Teams",
    "off.teams_one": "1 Team",
    "off.teams_none": "Keine Teams",
    "off.decks_empty": "Keine gespeicherten Teams im Import. Monster unten selbst wählen.",
    "off.ingame_team": "Aktuell im Spiel",
    "off.deck_loaded": "Deck {n} geladen: {names}",
    "off.need_unit": "Off-Optimierer: Bitte mindestens ein Monster auswählen.",
    "off.label_strategy": "Strategie",
    "off.label_enemy_spd": "Gegner-SPD",
    "off.enemy_spd_tip": "SPD des schnellsten Gegners im Kampf, mit Leader und Totem.<br>Ausgefüllt baut der Optimierer dein Team so, dass alle vor ihm ziehen.<br>Leer nimmt er einen Gegner, der so schnell ist wie dein schnellstes Monster.",
    "off.strategy_first_turn": "First Turn / Speed Tune",
    "off.strategy_first_turn_damage": "First Turn + Damage",
    "off.strategy_boosted": "Boosted Damage",
    "off.strategy_second_turn": "Second Turn",
    "off.strategy_bruiser": "Bruiser",
    "off.hint_first_turn": "Dein Team zieht zuerst, alle auf Tempo.",
    "off.hint_first_turn_damage": "Booster zieht zuerst, der Rest ist gerade schnell genug und geht in Schaden.",
    "off.hint_boosted_damage": "Eröffner auf Tempo, Angreifer nur auf Schaden.",
    "off.hint_second_turn": "Der Gegner zieht zuerst, die Reihenfolge gilt danach.",
    "off.hint_bruiser": "Alle halten viel aus. Supports sind dazu schnell, der Rest macht dazu Schaden.",
    "off.built": "{ok}/{total} Monster gebaut",
    "off.not_built": "nicht gebaut: {names}",
    "off.moves_first": "Zieht komplett vor Gegnern bis {spd} SPD, danach kommt er vor {name}",
    "off.mirror_ok": "Spiegel mit {spd} SPD hält",
    "off.mirror_cut": "Spiegel mit {spd} SPD kommt dazwischen",
    "off.mirror_accepted": "Spiegel mit {spd} SPD kommt dazwischen (bei Boosted Damage in Ordnung)",
    "off.too_slow": "Zu langsam für {enemy} SPD: {names}",
    "off.lacks_spd": "{name} fehlen {spd} SPD",
    "off.second_turn_ok": "Second Turn passt",
    "off.second_turn_fail": "Second Turn nicht sauber erreicht",
    "off.opening_title": "Simulierte Eröffnungszüge",
    "off.last_opening_title": "Eröffnungszüge der letzten Simulation",
    "off.opening_turn": "Tick {tick} · {name} · ATB {atb} %",
    "off.enemy": "Gegner",
    "off.details": "Technische Details: {details}",
    "result.team_opt_running": "Team „{name}“ wird optimiert",
    "result.rune_projected": "Rune ist erst +{level} und wird als +15 berechnet (Hauptwert {current} → {projected}).",
    "result.damage": "Schaden",
    "result.ehp": "EHP",
    "result.metrics_tip": "Schaden: ATK mit CRI Rate und CRI Dmg, ohne Skill-Multiplikator.<br>EHP: HP mit DEF verrechnet.",
    "result.metrics_tip_skill": "Schaden: stärkster oder gewählter Schadens-Skill mit Skill-Ups, CRI Rate und CRI Dmg, vor der DEF des Gegners.<br>EHP: HP mit DEF verrechnet.",
    "result.changes": "Neu: {runes} Runen, {artifacts} Artefakte",
    "result.no_changes": "Alles bleibt, wie es ist",
    "result.stays": "bleibt",
    "result.opt_name": "{mode}-Optimierung {ts}",

    # -- Saved optimization display names ------------------------

    # -- Stat Labels ---------------------------------------------
    "stat.HP": "HP",
    "stat.ATK": "ATK",
    "stat.DEF": "DEF",
    "stat.SPD": "SPD",
    "stat.CR": "CRI Rate",
    "stat.CD": "CRI Dmg",
    "stat.RES": "RES",
    "stat.ACC": "ACC",

    # -- Siege cards stat labels ---------------------------------
    "card_stat.HP": "HP",
    "card_stat.ATK": "ATK",
    "card_stat.DEF": "DEF",
    "card_stat.SPD": "SPD",
    "card_stat.CR": "CRI Rate",
    "card_stat.CD": "CRI Dmg",
    "card_stat.RES": "RES",
    "card_stat.ACC": "ACC",

    # -- Card labels ---------------------------------------------
    "card.defense": "Def {n}",

    # -- Artifact labels -----------------------------------------
    "artifact.attribute": "Attribut",
    "artifact.type": "Typ",
    "artifact.no_rune": "Keine Rune",
    "artifact.no_artifact": "Kein Artefakt",

    # -- Generische UI-Labels -----------------------------------
    "ui.artifact": "Artefakt",
    "ui.artifacts_title": "Artefakte",
    "ui.rune_id": "Rune ID",
    "ui.focus": "Fokus",
    "ui.slot": "Slot",
    "ui.main": "Main",
    "ui.main_stat": "Hauptwert",
    "ui.any": "Beliebig",
    "ui.none": "Keine",
    "picker.clear": "Auswahl leeren",
    "picker.remove": "{name} entfernen",
    "ui.class_short": "Kl.",

    # -- Update dialog -------------------------------------------
    "update.title": "Update verfügbar",
    "update.text": "Neue Version verfügbar: {latest}\nInstalliert: {current}",
    "update.open_release": "GitHub-Release jetzt öffnen?",
    "update.auto_failed": "Update fehlgeschlagen.",
    "update.wizard.step_info": "Info",
    "update.wizard.step_download": "Download",
    "update.wizard.step_done": "Fertig",
    "update.wizard.new_version": "Neue Version: {latest}  (aktuell: {current})",
    "update.wizard.release_notes": "Release Notes:",
    "update.wizard.downloading": "Wird heruntergeladen…",
    "update.wizard.installing": "Wird installiert…",
    "update.wizard.closing_in": "App schließt in {n} Sekunde(n)…",

    # -- Consent dialog ------------------------------------------
    "consent.title": "Daten & Datenschutz",
    "consent.body": (
        "<b>Pflichtdaten</b> – werden zur Bereitstellung und Absicherung der Lizenz verarbeitet:<br>"
        "• Lizenzschlüssel (gehasht) + Gerätefingerabdruck (gehasht) → Lizenzprüfung und Gerätebindung<br>"
        "• Ingame-Name &amp; Wizard-ID aus deiner Account-Datei → Zuordnung bei Supportanfragen<br>"
        "• Aktivierungszeitpunkt &amp; letzter Start → Lizenzstatus und Missbrauchserkennung<br>"
        "<i>Speicherort: lokal auf deinem Gerät &amp; Supabase (AWS eu-west-1, Irland). "
        "Speicherdauer: Solange die Lizenz aktiv ist. Löschung auf Anfrage möglich.</i><br><br>"
        "<b>Optionale Statistikdaten</b> – nur mit deiner Zustimmung:<br>"
        "• App-Version &amp; UI-Sprache → technische Nutzungsstatistik, keine Identifikation<br>"
        "<i>Speicherort: Supabase (AWS eu-west-1, Irland). Löschung jederzeit über Einstellungen → Statistikdaten vom Server löschen.</i><br><br>"
        "Wenn du nicht zustimmst, funktioniert die App weiterhin normal. "
        "Es werden dann nur die erforderlichen Daten verarbeitet. "
        "Deine Auswahl kannst du jederzeit in den Einstellungen ändern."
    ),
    "consent.accept": "Optionale Statistikdaten erlauben",
    "consent.decline": "Nur erforderliche Daten verwenden",
    "consent.privacy_policy": "Datenschutzerklärung",
    "settings.consent_stats_label": "Optionale Statistikdaten",
    "settings.consent_stats_hint": "App-Version und UI-Sprache werden mit deiner Lizenz verknüpft gespeichert.",
    "settings.consent_saved_on": "Statistikdaten werden ab jetzt gespeichert.",
    "settings.consent_saved_off": "Statistikdaten werden nicht mehr gespeichert.",
    "settings.consent_show_dialog": "Datenschutzhinweis",
    "settings.privacy": "Datenschutz",
    "settings.download": "Herunterladen",
    "settings.consent_clear_stats": "Statistikdaten vom Server löschen",
    "settings.consent_clear_stats_ok": "Statistikdaten wurden vom Server gelöscht.",
    "settings.consent_clear_stats_fail": "Löschen fehlgeschlagen. Bitte erneut versuchen.",
    "settings.export_my_data": "Meine gespeicherten Daten herunterladen",
    "settings.export_my_data_ok": "Datei gespeichert.",
    "settings.export_my_data_fail": "Export fehlgeschlagen.",
    "settings.export_yes": "Ja",
    "settings.export_no": "Nein",
    "settings.export_title": "Meine gespeicherten Daten",
    "settings.export_generated": "Erstellt am",
    "settings.export_app_id": "App",
    "settings.export_section_license": "Lizenz",
    "settings.export_license_type": "Lizenztyp",
    "settings.export_license_created": "Lizenz erstellt am",
    "settings.export_license_expires": "Lizenz läuft ab am",
    "settings.export_section_identity": "Identität",
    "settings.export_ingame_name": "Ingame-Name",
    "settings.export_wizard_id": "Wizard-ID",
    "settings.export_machine_fp": "Gerätefingerabdruck",
    "settings.export_section_timestamps": "Zeitstempel",
    "settings.export_activated_at": "Aktiviert am",
    "settings.export_last_seen": "Letzter Start",
    "settings.export_section_stats": "Optionale Statistikdaten",
    "settings.export_app_version": "App-Version",
    "settings.export_language": "UI-Sprache",
    "settings.export_section_consent": "Datenschutz-Zustimmung",
    "settings.export_consent_given": "Zustimmung erteilt",
    "settings.export_consent_at": "Zustimmung am",
    "settings.export_consent_version": "Zustimmungs-Version",
    "settings.export_section_cloud_lr": "Optimizer-Läufe (Cloud Learning)",
    "settings.export_cloud_lr_total": "Gesamt",
    "settings.export_cloud_lr_by_kind": "Je Optimizer",
    "settings.export_cloud_lr_range": "Zeitraum",
    "settings.export_section_cloud_build": "Build-Präferenzen (Cloud)",
    "settings.export_cloud_build_total": "Gesamt",
    "settings.export_cloud_build_by_mode": "Je Modus",
    "settings.export_cloud_build_units": "Distinkte Einheiten",
    "settings.export_cloud_build_range": "Zeitraum",
    "settings.export_cloud_unavailable": "Keine Cloud-Learning-Daten verfügbar.",

    # -- License dialog ------------------------------------------
    "license.title": "Lizenz Aktivierung",
    "license.enter_key": "Bitte gib deinen Serial Key ein.",
    "license.trial_remaining": "Trial ({remaining} gültig)",
    "license.trial": "Trial",
    "license.days": "{n} Tage",
    "license.hours": "{n} Stunden",
    "license.minutes": "{n} Minuten",
    "license.validating": "Lizenz wird geprüft…",

    # -- Help dialog ---------------------------------------------
    "help.title": "Anleitung",
    "help.content": (
        "<h2 style='color:#76d4c3;'>SW Team Optimizer – Kurzanleitung</h2>"
        "<table width='100%' cellspacing='0' cellpadding='0' style='border-collapse:collapse; margin:6px 0 14px 0;'>"
        "<tr>"
        "<td colspan='3' bgcolor='#16323a' style='padding:5px 10px; color:#76d4c3; font-weight:bold;'>"
        "Modi</td></tr><tr bgcolor='#202a33'><td style='padding:4px 10px; font-weight:bold;'>"
        "Siege</td><td style='padding:4px 10px;'>bis zu 10 Defs × 3 Monster</td>"
        "<td style='padding:4px 10px; color:#8b9aa6;'>Aktuell · Builder · Gespeichert</td></tr>"
        "<tr bgcolor='#1a2229'><td style='padding:4px 10px; font-weight:bold;'>WGB</td>"
        "<td style='padding:4px 10px;'>5 Defs × 3 Monster</td>"
        "<td style='padding:4px 10px; color:#8b9aa6;'>Builder · Gespeichert</td></tr>"
        "<tr bgcolor='#202a33'><td style='padding:4px 10px; font-weight:bold;'>RTA</td>"
        "<td style='padding:4px 10px;'>bis zu 25 Monster</td>"
        "<td style='padding:4px 10px; color:#8b9aa6;'>Aktuell · Builder · Gespeichert</td></tr>"
        "<tr bgcolor='#1a2229'><td style='padding:4px 10px; font-weight:bold;'>Off-Optimierer</td>"
        "<td style='padding:4px 10px;'>einzelne Teams für Arena, Siege und WGB</td>"
        "<td style='padding:4px 10px; color:#8b9aa6;'>Builder · Gespeichert</td></tr></table>"
        "<h3 style='color:#76d4c3; margin-top:14px;'>1 · Account importieren</h3><p>Mit <b>JSON importieren</b>"
        " lädst du deinen SWEX-Export. Für den automatischen Import aktiviere <b>SWTOAutoImport</b>"
        " in SWEX und melde dich bei laufendem SWEX im Spiel an. SWTO übernimmt den Export selbstständig.</p>"
        "<p>Die <b>Übersicht</b> zeigt Runen- und Artefakt-Effizienz. In der Liste <b>Runen-Sets</b> kannst du"
        " ein Set und anschließend einen Slot auswählen. Die Kurve zeigt dann nur noch diese Runen. Die"
        " <b>Monstersammlung</b> zeigt deine Monster und ihre Ausrüstung.</p><h3 style='color:#76d4c3; margin-top:14px;'>"
        "2 · Aktuelle Defs ansehen</h3><p><b>Siege → Aktuell</b>"
        " zeigt deine Ingame-Defs als Karten. Fährst du mit der Maus über Runen, Artefakte oder Relikt, siehst du deren Werte. <b>RTA → Aktuell</b>"
        " zeigt deine Ingame-RTA-Auswahl mit umschaltbarem Lead.</p>"
        "<h3 style='color:#76d4c3; margin-top:14px;'>3 · Teams im Builder</h3><p>Im <b>Builder</b>"
        " Teams zusammenstellen oder mit <b>Aktuelle … übernehmen</b>"
        " die Ingame-Aufstellung laden. Bei RTA Monster per <b>Hinzufügen</b>"
        " und ändere die Zugreihenfolge der nummerierten Karten per Drag &amp; Drop. Im <b>Off-Optimierer</b> wählst du"
        " eine Kachel (z. B. <b>Siege Offense</b>) und klickst dein Ingame-Team an. Die Kachel legt auch fest, welche"
        " Ausrüstung und welche Leader Skills zählen.</p>"
        "<h3 style='color:#76d4c3; margin-top:14px;'>"
        "4 · Build-Einstellungen</h3><p>Ohne eigene Vorgaben lädt SWTO Vorschläge im Hintergrund. Violette Chips"
        " und Auswahlfelder zeigen übernommene Vorschläge an.</p><ul><li><b>Sets</b>"
        " – Set 1 und 2 mit Mehrfachauswahl. Set 3 nur, wenn Set 1 und 2 beide 2er-Sets sind.</li>"
        "<li><b>Mainstats</b> – Slot 2/4/6, leer = beliebig.</li><li><b>Artefakte</b>"
        " – Mainstat und bis zu 2 Substats je Artefakt.</li><li><b>Min-Stats</b>"
        " – z. B. min. 200 SPD. Relikte zählen mit. Der Regler daneben sagt, wie wichtig der Stat ist.</li><li><b>Runen-Priorität</b>"
        " – links umschalten und Monster ziehen: niedrigere Zahl bekommt zuerst die besten Runen.</li><li><b>Zugreihenfolge</b>"
        " – die Nummern zeigen die Reihenfolge. Ändere sie per Ziehen oder über die Pfeile neben den Monstern."
        " Der SPD-Tick neben dem Namen legt den Geschwindigkeitsbereich für den gewählten Modus fest.</li>"
        "</ul><h3 style='color:#76d4c3; margin-top:14px;'>5 · Optimieren</h3><p>Du kannst direkt auf"
        " <b>Optimieren</b> klicken. Ohne Set-Vorgaben bewertet SWTO vollständige Sets anhand deiner Runen,"
        " der Monsterrolle und verfügbarer Empfehlungen. Eigene Vorgaben bleiben verbindlich.</p><ul><li><b>Smart</b>"
        " – Standard, für alle Modi empfohlen.</li><li><b>Maximum</b>"
        " – optimiert alle Monster gemeinsam, dauert länger.</li></ul>"
        "<h3 style='color:#76d4c3; margin-top:14px;'>6 · Speichern &amp; laden</h3><p>"
        "Im Ergebnis kannst du zwischen Teams und Monstern wechseln und die Werte bei vorhandener"
        " Ausgangsausrüstung vorher und nachher vergleichen. Mit <b>Speichern</b> legst du das Ergebnis unter <b>Gespeichert</b> ab.</p>"
        "<h3 style='color:#76d4c3; margin-top:14px;'>7 · Runen, Artefakte &amp; Relikte</h3><p>"
        "Unter <b>Runen &amp; Artefakte</b> kannst du dein Inventar filtern, die Effizienz von Runen und Artefakten"
        " vergleichen und sehen, auf welchen Monstern Relikte graviert sind. In Blau steht neben jedem Sub, welcher Gem"
        " und Grind bis zur maximalen Effizienz fehlt. Sortierst du nach einem Hero-Wert, gilt das für Hero, sonst für Legend."
        " Bei Artefakten steht in Blau, welcher Effekt sich zum Umwandeln lohnt und in was.</p>"
        "<h3 style='color:#76d4c3; margin-top:14px;'>8 · Spielstatistiken teilen</h3><p>Wähle im Spiel unter"
        " <b>Monster-Info → Statistiken</b> die Runen oder Artefakte. Das SWEX-Plugin übernimmt die Statistik."
        " In den <b>Einstellungen</b> kannst du das Teilen der aggregierten Werte einzeln aktivieren. Dein Account-Export"
        " bleibt lokal. Vorhandene Statistiken nutzen auch bestätigte Collab-Gegenstücke. Cloud-Learning für Full-Lizenzen"
        " ist eine separate Einstellung.</p>"
        "<h3 style='color:#76d4c3; margin-top:14px;'>9 · Updates</h3><p>SWTO prüft App-Updates und den Monster- und"
        " Skillkatalog im Hintergrund. Unter <b>Einstellungen → Über &amp; Updates</b> kannst du beide Prüfungen manuell starten."
        " Neue Katalogdaten sind ab dem nächsten App-Start verfügbar.</p>"
        "<h3 style='color:#76d4c3; margin-top:14px;'>Tipps</h3><ul><li>Im Runen-Chart mit <b>"
        "Strg + Mausrad</b> die Anzahl der Top-Runen ändern.</li><li>"
        "Maus über einen Datenpunkt zeigt Subs und Grinds der Rune.</li><li>"
        "Per <span style='color:#76d4c3'><b>Gem</b></span>"
        " getauschte Substats sind farbig markiert.</li><li>"
        "Tabs lassen sich per Drag &amp; Drop umsortieren.</li></ul>"
    ),

    # -- Optimizer messages --------------------------------------
    "opt.slot_no_runes": "Slot {slot}: keine Runen im Pool.",
    "opt.no_attr_artifact": "Kein Attribut-Artefakt (Typ 1) im Pool.",
    "opt.no_type_artifact": "Kein Typ-Artefakt (Typ 2) im Pool.",
    "opt.no_builds": "Keine Builds vorhanden.",
    "opt.feasible": "Build ist bzgl. Runen/Artefakten grundsätzlich machbar.",
    "opt.mainstat_missing": "Build '{name}': Slot {slot} Mainstat {allowed} nicht verfügbar.",
    "opt.no_artifact_match": (
        "Build '{name}': kein passendes Artefakt für "
        "{kind} (Fokus={focus}, Subs={subs})."
    ),
    "opt.set_too_many": "Build '{name}': Set-Option {opt} benötigt {pieces} Teile (>6).",
    "opt.set_not_enough": "Build '{name}': Set {set_id} braucht {pieces}, verfügbar {avail}.",
    "opt.infeasible": "Nicht machbar: Pool und Build-Vorgaben passen nicht zusammen.",
    "opt.not_feasible": "Nicht machbar: {detail}",
    "opt.diag_spd_bounds_conflict": "Widerspruch bei Kampf-SPD: Mindestwert {min} ist größer als Maximalwert {max}.",
    "opt.diag_min_spd_unreachable": "Min-SPD nicht erfüllbar: gefordert ≥ {min}, maximal möglich {max}.",
    "opt.diag_spd_cap_unreachable": "SPD-Grenze nicht erfüllbar: gefordert ≤ {max}, minimal möglich {min}.",
    "opt.diag_build_spd_conflict": "Build '{name}': SPD-Vorgaben widersprechen sich ({lo}..{hi}).",
    "opt.diag_build_spd_out_of_range": "Build '{name}': geforderter SPD-Bereich {lo}..{hi} liegt außerhalb des möglichen Bereichs {min}..{max}.",
    "opt.diag_build_min_stat": "Build '{name}': Mindestwert {stat} ≥ {target} nicht erfüllbar (maximal möglich {max}).",
    "opt.lock_rune_unavailable": "Fixierung verletzt: Rune {rune} ist für Slot {slot} nicht verfügbar.",
    "opt.lock_artifact_unavailable": "Fixierung verletzt: Artefakt {artifact} ist für Typ {type} nicht verfügbar.",
    "opt.diag_generic": "Vorgaben nicht erreichbar (Mindestwerte, SPD-Tick, Zugreihenfolge oder Fixierungen).",
    "opt.blocked_by": "{constraint} ist nicht erreichbar – ohne diese Vorgabe wäre der Build machbar.",
    "opt.constraint_min_stat": "Mindestwert {stat} ≥ {value}",
    "opt.constraint_spd_tick": "SPD-Tick",
    "opt.constraint_spd_cap": "Zugreihenfolge: SPD ≤ {value} (muss langsamer sein als die Monster davor)",
    "opt.constraint_spd_floor": "SPD-Untergrenze ≥ {value}",
    "opt.internal_no_rune": "Interner Fehler: Slot {slot} keine Rune.",
    "opt.internal_no_artifact": "Interner Fehler: Artefakt-Typ {art_type} fehlt.",
    "opt.no_units": "Keine Monster.",
    "opt.ok": "OK",
    "opt.cancelled": "Optimierung abgebrochen.",
    "opt.progress.step_prep": "Vorbereitung",
    "opt.progress.step_run": "Optimierung",
    "opt.progress.step_defense": "Verteidigung",
    "opt.progress.step_offense": "Angriffsteams",
    "opt.partial_fail": "Fertig, aber mindestens ein Monster konnte nicht gebaut werden.",
    "opt.smart_done": "{prefix} Smart: {passes}/{total} Solver-Durchläufe über {runes} Runen in {seconds}s.",
    "opt.stable_solution": "stabile Lösung ohne weitere Verbesserung",
    "opt.no_improvement": "keine Verbesserung in den letzten Durchläufen",
    "opt.multi_pass": (
        "{prefix} Multi-Pass aktiv: bestes Ergebnis aus {used} "
        "Durchläufen (Pass {pass_idx})."
    ),
    "opt.multi_pass_early": (
        "{prefix} Multi-Pass aktiv: bestes Ergebnis aus {used} von {planned} "
        "geplanten Durchläufen (Pass {pass_idx}); vorzeitig gestoppt "
        "({reason})."
    ),

    # -- Update service messages ---------------------------------
    "svc.no_repo": "Kein GitHub-Repo konfiguriert (github_repo fehlt).",
    "svc.no_version": "Kein release-fähiger app_version-Wert gesetzt.",
    "svc.check_failed": "Update-Prüfung fehlgeschlagen: {detail}",
    "svc.invalid_response": "Update-Prüfung: ungültige API-Antwort.",
    "svc.unexpected_format": "Update-Prüfung: unerwartetes Datenformat.",
    "svc.no_asset": "Kein passendes Download-Asset im Release gefunden.",
    "svc.download_http_fail": "Download fehlgeschlagen (HTTP {status}).",
    "svc.download_failed": "Download fehlgeschlagen: {detail}",
    "svc.download_ok": "Update erfolgreich heruntergeladen.",
    "svc.auto_zip_only_frozen": "Update per ZIP ist nur in der EXE-Version verfügbar.",
    "svc.auto_install_dir_missing": "Installationsordner nicht gefunden.",
    "svc.auto_exe_missing": "Aktuelle EXE wurde nicht gefunden.",
    "svc.auto_install_failed": "Automatische Installation fehlgeschlagen: {detail}",
    "svc.auto_relaunch_failed": "Update installiert, aber Neustart fehlgeschlagen: {detail}",
    "svc.auto_zip_installed": "Update installiert. App wird neu gestartet.",
    "svc.auto_installer_failed": "Installer konnte nicht gestartet werden: {detail}",
    "svc.auto_installer_started": "Windows-Setup wurde gestartet.",
    "svc.auto_updater_launch_failed": "Updater konnte nicht gestartet werden: {detail}",
    "svc.auto_updater_state_invalid": "Updater-Start fehlgeschlagen: {detail}",

    # -- License service messages --------------------------------
    "lic.invalid_response": "Ungültige Server-Antwort ({status}).",
    "lic.server_error": "Server-Fehler ({status}).",
    "lic.activation_failed": "Aktivierung fehlgeschlagen.",
    "lic.activated": "Lizenz aktiviert.",
    "lic.check_failed": "Lizenzprüfung fehlgeschlagen.",
    "lic.valid": "Lizenz gültig.",
    "lic.valid_cached": "Lizenz temporär aus lokalem Cache verifiziert.",
    "lic.no_key": "Kein Key eingegeben.",
    "lic.network_error": "Netzwerkfehler bei Lizenzprüfung: {detail}",
    "lic.not_configured": "Lizenz-Server nicht konfiguriert (license_config.json fehlt/unvollständig).",

    # -- Overview widget -----------------------------------------
    "overview.monsters": "Monster",
    "overview.runes": "Runen ab +12",
    "overview.rune_eff": "Runen-Effizienz",
    "overview.best_rune": "Beste Rune",
    "overview.art_eff": "Artefakt-Effizienz",
    "overview.rune_sets": "Runen-Sets",
    "overview.drill_hint": "Klick auf eine Zeile zeigt Slots, dann Mainstats, und filtert die Kurve",
    "overview.quality_legend": "Legend",
    "overview.quality_hero": "Hero",
    "overview.quality_rare": "Rare",
    "overview.quality_magic": "Magic",
    "overview.quality_normal": "Normal",
    "overview.quality_other": "Andere",
    "overview.series_current": "Aktuell",
    "overview.series_hero_max": "Hero max",
    "overview.series_legend_max": "Legend max",
    "overview.series_attr_art": "Attribut-Artefakte",
    "overview.series_type_art": "Typ-Artefakte",
    "overview.rank": "Rang #{idx}",
    "overview.efficiency": "Effizienz",
    "overview.quality": "Qualität",
    "tooltip.ancient": "Antik",

    # -- Monster collection --------------------------------------
    "collection.no_import": "Bitte zuerst einen Account importieren.",
    "collection.search": "Monster suchen…",
    "collection.sort.nat": "Sortierung: Nat ★",
    "collection.sort.name": "Sortierung: Name",
    "collection.sort.element": "Sortierung: Element",
    "collection.sort.skillups": "Sortierung: fehlende Skill-Ups",
    "collection.sort.newest": "Sortierung: neueste zuerst",
    "collection.count": "{shown} / {total} Monster",
    "collection.missing_total": "{n} Skill-Ups fehlen",
    "collection.no_match": "Keine Monster für diese Filter.",
    "collection.reset": "Zurücksetzen",
    "collection.stars": "Sterne",
    "collection.elem.fire": "Feuer",
    "collection.elem.water": "Wasser",
    "collection.elem.wind": "Wind",
    "collection.elem.light": "Licht",
    "collection.elem.dark": "Dunkel",
    "collection.none": "Keine Einträge.",
    "collection.filter_missing_skillups": "Fehlende Skill-Ups",
    "collection.skill_level": "{current} / {max}",
    "collection.skill_max": "MAX",
    "collection.detail_team_memberships": "Teams",
    "collection.detail_form_title": "Form {index}",

    # -- RTA overview --------------------------------------------
    "rta.lead": "<b>Lead:</b>",
    "rta.no_lead": "Ohne Lead",

    # -- RTA validation messages ---------------------------------
    "rta.no_monsters": "RTA: Keine Monster ausgewählt.",
    "rta.duplicate": "RTA: '{name}' ist doppelt ausgewählt.",
    "rta.ok": "RTA: OK ({count} Monster).",

    # -- Tabs (Einstellungen) ------------------------------------
    "tab.settings": "Einstellungen",

    # -- Settings tab --------------------------------------------
    "settings.group_account": "Konto",
    "settings.import": "Account-Import",
    "settings.license": "Lizenz",
    "settings.new_key": "Neuer Key",
    "settings.group_cloud": "Cloud & Community",
    "settings.group_appearance": "Darstellung",
    "settings.group_optimizer": "Optimierer",
    "settings.group_data": "Daten & Datenschutz",
    "settings.group_about": "Über & Updates",
    "settings.about_privacy_policy": "Datenschutzerklärung",

    "settings.btn_import": "JSON importieren…",
    "settings.btn_clear_snapshot": "Snapshot löschen",
    "settings.label_no_import": "Kein Import geladen.",

    "settings.label_license_type_trial": "Trial ({remaining} verbleibend)",
    "settings.label_license_type_full": "Vollversion",
    "settings.license_key_click_hint": "Key kopieren",
    "settings.license_key_copied": "Lizenz-Key in die Zwischenablage kopiert.",
    "settings.label_no_license": "Keine Lizenz aktiv.",
    "settings.license_activated": "Lizenz erfolgreich aktiviert.",
    "settings.license_activation_failed": "Aktivierung fehlgeschlagen: {message}",
    "settings.cloud_learning_optin": "Cloud-Learning",
    "settings.cloud_learning_optin_hint": "Teilt Daten online zum Verbessern. Aus: Learning bleibt vollständig lokal.",
    "settings.share_rune_stats": "Runenstatistiken teilen",
    "settings.share_artifact_stats": "Artefaktstatistiken teilen",
    "settings.share_stats_hint": "Teilt die aggregierten Werte, die SWEX aus Monster-Info erhält, mit dem gemeinsamen Katalog. Dein Spielprofil bleibt lokal.",
    "settings.cloud_learning_optin_unavailable": "Cloud-Learning ist nur mit Vollversion verfügbar.",
    "settings.cloud_learning_saved_on": "Cloud-Learning aktiviert.",
    "settings.cloud_learning_saved_off": "Cloud-Learning deaktiviert (nur lokal).",
    "settings.desktop_mobile_sync_optin": "Desktop-zu-Mobile-Sync",
    "settings.desktop_mobile_sync_optin_hint": "Überträgt Desktop-Optimierungen für die mobile Anzeige.",
    "settings.desktop_mobile_sync_optin_unavailable": "Desktop-zu-Mobile-Sync ist nur mit Vollversion verfügbar.",
    "settings.desktop_mobile_sync_saved_on": "Desktop-zu-Mobile-Sync aktiviert.",
    "settings.desktop_mobile_sync_saved_off": "Desktop-zu-Mobile-Sync deaktiviert.",
    "settings.btn_release_mobile_device": "Gerät freigeben",
    "settings.release_mobile_unavailable": "Mobile-Gerät freigeben ist nur mit Vollversion verfügbar.",
    "settings.release_mobile_in_progress": "Mobile-Gerätebindung wird freigegeben…",
    "settings.release_mobile_success": (
        "Mobile-Geräte freigegeben (Geräte: {devices}, Aktivierungen: {activations}, Sessions: {sessions})."
    ),
    "settings.release_mobile_no_device": "Kein zusätzliches Mobile-Gerät gefunden.",
    "settings.release_mobile_failed": "Mobile-Gerätebindung konnte nicht freigegeben werden.",
    "settings.release_mobile_failed_reason": "Mobile-Gerätebindung konnte nicht freigegeben werden: {reason}",
    "settings.confirm_release_mobile_device": (
        "Altes Mobile-Gerät für diese Lizenz freigeben?\n\n"
        "Dadurch kann ein neues Handy erneut mit dem Key verknüpft werden."
    ),
    "settings.confirm_release_mobile_device_second": (
        "Letzte Bestätigung:\n\n"
        "Vorhandene Mobile-Aktivierungen/Sessions dieser Lizenz werden entfernt.\n"
        "Fortfahren?"
    ),
    "settings.community_trends_optin": "Community-Build-Trends",
    "settings.community_trends_optin_hint": "Zusätzliche Vorauswahl für Sets, Mainstats und Artefakte.",
    "settings.community_trends_requires_cloud": "Community-Build-Trends benötigen aktiviertes Cloud-Learning.",
    "settings.community_trends_optin_unavailable": "Community-Build-Trends sind nur mit Vollversion verfügbar.",
    "settings.community_trends_saved_on": "Community-Build-Trends aktiviert.",
    "settings.community_trends_saved_off": "Community-Build-Trends deaktiviert.",
    "settings.community_set_limit_label": "Set-Kombis",
    "settings.community_mainstat_limit_label": "Mainstats",
    "settings.community_art_substat_limit_label": "Artefakt-Substats",
    "settings.community_limits_hint": "So viele der Top-Vorschläge aus der Community werden übernommen.",
    "settings.community_set_limit_saved": "Community-Setauswahl: Top {n}.",
    "settings.community_mainstat_limit_saved": "Community-Mainstat-Auswahl: Top {n}.",
    "settings.community_art_substat_limit_saved": "Community-Artefakt-Substats: Top {n}.",
    "settings.btn_delete_cloud_data": "Alle löschen",
    "settings.cloud_data": "Cloud-Daten",
    "settings.cloud_delete_unavailable": "Cloud-Daten löschen ist nur mit Vollversion verfügbar.",
    "settings.cloud_delete_in_progress": "Cloud-Daten werden gelöscht…",
    "settings.cloud_delete_success": "Cloud-Daten gelöscht (Learning-Läufe: {learning_runs}, Build-Events: {build_events}).",
    "settings.cloud_delete_failed": "Cloud-Daten konnten nicht gelöscht werden.",
    "settings.cloud_delete_failed_reason": "Cloud-Daten konnten nicht gelöscht werden: {reason}",
    "settings.confirm_delete_cloud_data": (
        "Wirklich ALLE Cloud-Daten zu dieser Lizenz löschen?\n\n"
        "Das entfernt deine hochgeladenen Learning-Läufe und Community-Build-Events dauerhaft vom Server.\n"
        "Diese Aktion kann nicht rückgängig gemacht werden."
    ),
    "settings.confirm_delete_cloud_data_second": (
        "Letzte Bestätigung:\n\n"
        "Die Cloud-Daten werden dauerhaft gelöscht und sind auf keinem Gerät wiederherstellbar.\n"
        "Fortfahren?"
    ),

    "settings.label_language": "Sprache",

    "settings.extra_info_optin": "Zusatzinfos",
    "settings.extra_info_hint": "Zeigt Fortschritt und Debug-Details.",
    "settings.extra_info_saved_on": "Zusatzinfos aktiviert.",
    "settings.extra_info_saved_off": "Zusatzinfos deaktiviert.",

    "settings.btn_reset_presets": "Build-Presets",
    "settings.btn_clear_optimizations": "Optimierungen",
    "settings.btn_clear_teams": "Teams",
    "settings.clear_local": "Lokale Daten löschen",
    "settings.broken_set_exclude_label": "Sets für Broken-Slots ausschließen",
    "settings.broken_set_exclude_hint": (
        "Wenn ein Build nur teilweise Set-Vorgaben nutzt (z. B. Swift + broken), "
        "werden diese Sets auf Broken-Slots blockiert, damit sie für andere Builds frei bleiben."
    ),
    "settings.broken_set_exclude_saved": "Ausgeschlossene Broken-Slot-Sets gespeichert: {sets}",
    "settings.confirm_reset_presets": "Wirklich alle Build-Presets auf Standard zurücksetzen?",
    "settings.confirm_clear_optimizations": "Wirklich alle gespeicherten Optimierungen löschen?",
    "settings.confirm_clear_teams": "Wirklich alle Teams löschen?",
    "settings.confirm_clear_snapshot": "Importierten Account und wartenden SWEX-Export aus SWTO löschen?",
    "settings.inbox_clear_failed": "Der Account-Snapshot wurde gelöscht. Die Datei im SWEX-Eingangsordner konnte nicht gelöscht werden.",
    "settings.confirm_title": "Bestätigen",
    "settings.data_cleared": "{name} gelöscht.",

    "settings.btn_check_update": "Nach Updates suchen",
    "settings.update_checking": "Suche nach Updates…",
    "settings.update_no_update": "Du verwendest die neueste Version ({version}).",
    "settings.update_error": "Update-Prüfung fehlgeschlagen.",

    "settings.about_creator": "Ersteller: {name}",
    "settings.btn_open_discord_dm": "Discord-DM öffnen",
    "settings.contact": "Kontakt",
    "settings.btn_report_bug": "Fehler melden",
    "settings.bug_report_title": "Fehler melden",
    "settings.bug_report_hint": "Beschreibe den Fehler (z. B. Schreibfehler, falscher Text, falsche Übersetzung):",
    "settings.bug_report_open": "Als GitHub-Issue öffnen",
    "settings.discord_opened": "Discord wurde geöffnet. Schreibe {handle} eine DM.",
    "settings.discord_open_failed": "Discord konnte nicht geöffnet werden. Kontakt: {handle}",
    "settings.about_open_source": (
        "Open Source: "
        "<a href='https://www.qt.io/'>PySide6 (Qt)</a>, "
        "<a href='https://developers.google.com/optimization'>OR-Tools</a>, "
        "<a href='https://requests.readthedocs.io/'>Requests</a>"
    ),
    "settings.about_data_sources": (
        "Datenquellen: "
        "<a href='https://swarfarm.com/api/'>Swarfarm API</a> "
        "(Monster, Skills, Skill-Icons)."
    ),
    "settings.about_data_dir": "Datenverzeichnis",
    "settings.about_com2us": (
        "Summoners War, alle Monster, Icons und Spielinhalte sind Eigentum von "
        "<a href='https://www.com2us.com/'>Com2uS</a>. "
        "Dieses Tool ist ein inoffizielles Drittanbieter-Projekt und steht in keiner Verbindung zu Com2uS."
    ),

    # -- Farming-Priorität ---------------------------------------
    "tab.farming_priority": "Farming-Prio",
    "farming.btn_refresh": "Aktualisieren",
    "farming.no_runes": "Keine Runen im Account gefunden.",
    "farming.top_no_data": "Noch keine Farming-Empfehlung verfügbar.",
    "farming.summary_sets": "{sets} Sets analysiert | {runes} Runen | Ø Eff. {eff}% | Ø Hero-Potenzial +{gain}%",
    "farming.sets_header": "Runen-Sets (accountweit)",
    "farming.col_set": "Set",
    "farming.col_count": "Runen",
    "farming.col_eff": "Ø Eff.",
    "farming.col_hero_max": "Ø Hero Max",
    "farming.col_potential": "Potenzial",
    "farming.col_recommendation": "Empfehlung",
    "farming.reco_grinds": "Zuerst Grinds/Gems farmen ({dungeon})",
    "farming.reco_farm_set": "Set-Dungeon farmen ({dungeon})",
    "farming.reco_intangible": "Intangible ist nicht direkt farmbar (Drop aus allen Runen-Dungeons)",
    "farming.reco_ok": "Aktuell solide",
    "farming.artifacts_summary": "Artefakte: {count} analysiert | Ø Eff. {eff}% (Attribut {eff_t1}% | Typ {eff_t2}%) | {recommendation}",
    "farming.artifacts_no_data": "Artefakte: keine Daten verfügbar.",
    "farming.artifacts_farm": "Artefakte farmen",
    "farming.artifacts_ok": "Artefakt-Qualität ist okay",
    "farming.top_grinds": "Top-Prio: Grind/Gem-Farming ({dungeon}) - {set_name} hat +{gain}% Ø Hero-Potenzial.",
    "farming.top_artifacts": "Top-Prio: Artefakt-Farming ({dungeon}) - Ø Artefakt-Effizienz liegt nur bei {eff}%.",
    "farming.top_set": "Top-Prio: {dungeon} farmen - {set_name} ist mit {eff}% durchschnittlicher Effizienz dein schwächstes Set.",
    "farming.dungeon_overview_header": "Dungeon-Farming Überblick",
    "farming.dungeon_overview_header_count": "Dungeon-Farming Überblick ({count})",
    "farming.artifacts_header": "Artefakt-Status",
    "farming.artifacts_attr": "Attribut-Artefakte · Effizienz",
    "farming.artifacts_type": "Typ-Artefakte · Effizienz",
    "farming.artifacts_reco": "Empfehlung: {recommendation}",
    "farming.dungeon_note_sets": "{sets} Sets | {runes} Runen",
    "farming.dungeon_note_grinds": "Ø Grind/Gem-Potenzial +{gain}%",
    "farming.dungeon_note_artifacts": "{count} Artefakte analysiert",
    "farming.dungeon_component_quality": "Aktuelle Qualität",
    "farming.dungeon_component_potential": "Aktuell grindbares Potenzial",
    "farming.raid_breakdown": "Raid-Check",
    "farming.raid_missing": "fehlende Grinds",
    "farming.raid_missing_value": "fehlender Grind-Wert",
    "farming.raid_one_missing": "Davon nur 1 Grind bis Hero-Max: {count}",
    "farming.dungeon_giants": "Giants",
    "farming.dungeon_dragons": "Dragons",
    "farming.dungeon_necro": "Necropolis",
    "farming.dungeon_spiritual": "Spiritual Realm",
    "farming.dungeon_steel": "Steel Fortress",
    "farming.dungeon_rift": "Rift-Dungeon",
    "farming.dungeon_punisher": "Punisher Crypt",
    "farming.dungeon_raid": "Rift-Raid",
    "farming.dungeon_artifacts": "Steel Fortress / Punisher's Crypt",
    "farming.dungeon_unknown": "Unbekannter Dungeon",
}
