"""English translations."""

STRINGS: dict[str, str] = {
    # -- Main Window ---------------------------------------------
    "main.title": "SW Team Optimizer",
    "main.import_btn": "Import JSON",
    "main.no_import": "No import loaded.",
    "main.swex_source": "SWEX plugin",
    "main.swex_invalid": "The file does not contain a valid SWEX account export.",
    "main.swex_imported": "Account imported from the SWEX plugin.",
    "main.swex_import_failed": "SWEX import failed: {detail}",
    "settings.btn_check_catalog": "Check monster and skill data",
    "settings.catalog_idle": "The game catalog is checked automatically after startup.",
    "settings.catalog_checking": "Checking monster and skill data…",
    "settings.catalog_skipped": "The automatic check runs at most once a day.",
    "settings.catalog_current": "Monster and skill data are up to date.",
    "settings.catalog_updated": "New monster and skill data will be available after restarting the app.",
    "settings.catalog_unavailable": "The game catalog is currently unavailable. Existing data remains available.",
    "overview.empty": "Import a SWEX JSON export to see your monster collection, rune stats, and artifacts.",
    "main.import_label": "Import: {source}",
    "main.import_failed": "Import failed",
    "main.file_dialog_title": "Select Summoners War JSON",
    "main.file_dialog_filter": "JSON (*.json);;All files (*.*)",
    "main.search_placeholder": "Search monster…",
    "main.snapshot_title": "Load snapshot",
    "main.snapshot_failed": "Could not load snapshot:\n{exc}",
    "main.source_unknown": "Original name unknown",
    "main.import_outdated_title": "Import outdated",
    "main.import_outdated_msg": "The current import \"{source}\" is from {date} and older than 1 month.\n\nPlease import a current JSON file to keep your data up to date.",

    # -- Tabs (group tabs) ---------------------------------------
    "tab.overview": "Overview",
    "tab.monster_collection": "Monster Collection",
    "tab.siege_group": "Siege",
    "tab.wgb_group": "World Guild Battle",
    "tab.rta_group": "RTA",
    "tab.rune_optimization": "Runes && Artifacts",
    # -- Sub-tabs (within groups) --------------------------------
    "tab.subtab_current": "Current",
    "tab.subtab_builder": "Builder",
    "tab.subtab_saved": "Saved",
    "rune_opt.subtab_runes": "Runes",
    "rune_opt.subtab_artifacts": "Artifacts",
    "rune_opt.subtab_relics": "Relics",
    "rune_opt.subtab_gem_suggestions": "Gem Suggestions",
    # -- Legacy tab keys (for compatibility) ---------------------
    "tab.siege_current": "Siege Defenses (current)",
    "tab.rta_current": "RTA (current)",
    "tab.siege_builder": "Siege Builder (Custom)",
    "tab.siege_saved": "Siege Optimizations (saved)",
    "tab.wgb_builder": "GWB Builder (Custom)",
    "tab.wgb_saved": "GWB Optimizations (saved)",
    "tab.rta_builder": "RTA Builder (Custom)",
    "tab.rta_saved": "RTA Optimizations (saved)",

    # -- Buttons -------------------------------------------------
    "btn.add": "Add",
    "btn.remove": "Remove",
    "btn.close": "Close",
    "btn.cancel": "Cancel",
    "btn.save": "Save",
    "btn.saved": "Saved",
    "btn.delete": "Delete",
    "btn.yes": "Yes",
    "btn.no": "No",
    "btn.validate": "Check",
    "btn.validate_pools": "Check teams",
    "btn.builds": "Build Settings",
    "btn.optimize": "Optimize",
    "btn.activate": "Activate",
    "btn.quit": "Quit",
    "btn.later": "Later",
    "btn.release_page": "Release Page",
    "btn.install_update": "Update",
    "btn.new_team": "New Team",
    "btn.edit_team": "Edit Team",
    "btn.delete_team": "Delete Team",
    "btn.optimize_team": "Optimize Team",
    "btn.take_siege": "Load current Siege defs",
    "btn.take_rta": "Load current RTA monsters",
    "btn.restore_saved_preset": "Restore saved preset",

    # -- Labels --------------------------------------------------
    "label.passes": "Passes",
    "label.workers": "Cores",
    "order.turn_hint": "Turn order: 1 moves first. Drag rows or use ▲▼ to change it.",
    "order.turn_badge": "Turn position in the team",
    "order.move_up": "Move earlier",
    "order.move_down": "Move later",
    "order.status_tick_missing": "tick missing",
    "order.status_lead_missing": "lead missing",
    "order.status_tick_lead_missing": "tick+lead missing",
    "label.mode": "Mode",
    "profile.smart": "Smart",
    "profile.fast": "Fast",
    "profile.balanced": "Balanced",
    "profile.manual": "Manual (CPU)",
    "profile.maximum": "Maximum",
    "label.saved_opt": "Saved Optimization:",
    "label.team": "Team",
    "label.team_name": "Team Name",
    "label.units": "units",
    "label.defense": "Def {n}",
    "builder.lead": "Lead {stat} +{n}%",
    "builder.also_in": "{name} also in def {n}",
    "builder.pick": "Pick monster",
    "builder.paused": "paused",
    "builder.add": "Add def",
    "builder.add_free": "{n} of {total} left",
    "builder.selected_one": "1 def selected · {m} monsters",
    "builder.selected": "{n} defs selected · {m} monsters",
    "builder.optimize_one": "Optimize 1 def",
    "builder.optimize": "Optimize {n} defs",
    "label.offense": "Offense {n}",
    "label.active": "Active",
    "label.import_account_first": "Import an account first.",
    "label.no_teams": "No teams defined.",
    "label.no_team_selected": "No team selected.",
    "label.no_units": "No monsters.",
    "label.error": "Error",
    "label.spd_tick_short": "Tick",
    "label.effect_spd_buff": "SPD+",
    "label.effect_atb_boost": "ATB",

    # -- Tooltips ------------------------------------------------
    "tooltip.load_current_runes": "Load currently equipped rune sets and mainstats for all monsters.",
    "tooltip.load_current_runes_unit": "Load currently equipped rune sets and mainstats for this monster.",
    "tooltip.restore_saved_preset": "Restore the build settings that were loaded when this dialog was opened.",
    "tooltip.load_community_trends": "Load community build trends (sets/mainstats/artifacts) for this monster.",
    "tooltip.load_community_trends_all": "Load community build trends (sets/mainstats/artifacts) for all monsters.",
    "tooltip.set_multi": "Multi-select. After first selection only same-size sets (2-piece/4-piece).",
    "tooltip.set3": "Only active when Set 1 and Set 2 are both 2-piece sets.",
    "tooltip.art_attr_focus": "Attribute artifact: HP/ATK/DEF (multi-select, empty = any).",
    "tooltip.art_type_focus": "Type artifact: HP/ATK/DEF (multi-select, empty = any).",
    "tooltip.art_sub": "{kind} artifact: pick a substat (empty = any).",
    "tooltip.passes": "Number of optimizer passes (1 = single pass only).",
    "tooltip.workers": "Number of CPU cores/threads used by the solver (max 90% of available cores).",
    "tooltip.spd_tick": "Optional SPD tick per monster. Enforces the corresponding SPD breakpoint.",
    "tooltip.effect_spd_buff": "When enabled, an SPD buff after this unit's turn is considered.",
    "tooltip.effect_atb_boost": "When enabled, an ATB push in % is considered.",
    "tooltip.team_slot_leader": "In Siege/GWB, the first monster (slot 1) defines the team's leader skill.",
    "tooltip.siege_optimize_check": "On: this def gets optimized. Off: it stays as it is.",
    "tooltip.clear_slot": "Clear this slot",
    "tooltip.clear_defense": "Clear entire defense",
    "tooltip.builds": "Edit build presets (rune sets, main stats, sub stats)",
    "tooltip.siege_block_excluded": "Runes and artifacts of monsters in paused defs stay where they are and are not available to the optimizer.",
    "chk.siege_block_excluded": "Lock gear of paused defs",
    "tooltip.optimize_order_priority": (
        "Drag & Drop order = optimization order. "
        "Especially important for Fast/Balanced, because earlier monsters "
        "pick first from the shared rune/artifact pool."
    ),

    # -- Group Boxes ---------------------------------------------
    "group.opt_order": "Optimization Order (Drag & Drop)",
    "group.turn_order": "Turn Order per Team (Drag & Drop)",
    "group.rta_select": "RTA turn order (up to 25 monsters, drag & drop)",
    "group.build_runes": "Runes",
    "group.build_stat_targets": "Stat targets",
    "build.stat_targets_hint": "Min = total value on the monster profile (base + runes + relic, without leader skill and totem). Priority weights the stat in the optimizer (0 = ignore, 0.5 = normal, 1 = double).",
    "build.nav_teams": "By team",
    "build.nav_priority": "Rune priority",
    "build.priority_n": "Rune priority {n}",
    "build.turn": "Turn {n}",
    "build.tick": "SPD tick",
    "build.no_tick": "no tick",
    "build.no_min": "no min",
    "build.stat_targets_short": "Minimum and importance",
    "build.weight_0": "ignore",
    "build.weight_1": "low",
    "build.weight_2": "normal",
    "build.weight_3": "high",
    "build.weight_4": "very high",
    "tooltip.load_template": "Loads your saved template for this monster (runes and artifacts).",
    "tooltip.load_template_missing": "No template saved for this monster yet.",
    "tooltip.load_template_all": "Loads the saved templates for all monsters.",
    "tooltip.save_template": "Remembers sets, main stats and artifacts as the template for this monster.",
    "build.load": "Load template",
    "build.save": "Save as template",
    "build.community": "Community trend",
    "build.current": "Current runes",
    "build.for_all": "For all monsters",
    "build.col_base": "Base",
    "build.use_current": "Click to use the current value as minimum.",
    "build.sub1": "Sub 1",
    "build.sub2": "Sub 2",
    "build.slot": "Slot {n}",
    "build.flat_main": "Flat value (rarely useful)",
    "group.build_rune_sets": "Rune Sets",
    "group.build_mainstats": "Mainstats",
    "group.build_artifacts": "Artifacts",
    "tooltip.stat_weights": "Scale how important each stat is for the optimizer score (0.0 = ignore, 1.0 = full weight). Does not affect minimum stat constraints.",

    # -- Table Headers -------------------------------------------
    "header.monster": "Monster",
    "header.set1": "Set 1",
    "header.set2": "Set 2",
    "header.set3": "Set 3",
    "header.stat": "Stat",
    "header.base": "Base",
    "header.runes": "Runes",
    "header.totem": "Totem",
    "header.leader": "Leader",
    "header.total": "Total",
    "header.value": "Value",
    "header.before": "Before",
    "header.after": "After",
    "header.delta": "Delta",
    "rune_opt.col.symbol": "Rune",
    "rune_opt.col.set": "Set",
    "rune_opt.col.quality": "Quality / Ancient",
    "rune_opt.col.slot": "Slot",
    "rune_opt.col.upgrade": "+",
    "rune_opt.col.substats": "Substats",
    "rune_opt.col.gem_grind": "Gem/Grind",
    "rune_opt.col.monster": "Monster",
    "rune_opt.col.current_eff": "Eff now",
    "rune_opt.col.hero_max_eff": "Max eff (Hero)",
    "rune_opt.col.legend_max_eff": "Max eff (Legend)",
    "rune_opt.col.hero_potential": "Hero Potential",
    "rune_opt.col.legend_potential": "Legend Potential",
    "rune_opt.gem_grind_status": "Gems: {gems} | Grinds: {grinds}",
    "rune_opt.quality_ancient": "{quality} (Ancient)",
    "rune_opt.filter_reset": "Reset",
    "rune_opt.filter_inventory": "Inventory only",
    "rune_opt.search_placeholder": "Search set, stat, monster…",
    "rune_opt.hint_no_import": "Please import an account first.",
    "rune_opt.hint_no_rows": "No runes at +12 or higher found.",
    "rune_opt.hint_no_filter_rows": "No runes match these filters.",
    "rune_opt.count": "Runes at +12 or higher: {n}",
    "rune_opt.count_filtered": "Runes at +12 or higher: {shown} / {total}",
    "rune_opt.sort_label": "Sort:",
    "rune_opt.card_max": "max {v}%",
    "rune_opt.card_max_hero": "Hero max {v}%",
    "rune_opt.plan_gem": "Gem {v}",
    "rune_opt.plan_grind": "Grind +{v}",

    # -- Gem Suggestions -----------------------------------------
    "gem_sug.account_pattern": "Account gem pattern ({total} gems total): {stats}",
    "gem_sug.account_pattern_none": "No gems found in account yet.",
    "gem_sug.count_filtered": "Gem suggestions: {shown} / {total}",
    "gem_sug.hint_no_rows": "No runes at +12 or higher without a gem found.",
    "gem_sug.hint_no_filter_rows": "No runes match the selected filter.",
    "gem_sug.col.swap": "Suggested Gem Swap",
    "gem_sug.col.account_freq": "Acct. Freq.",
    "gem_sug.col.inventory": "Gem Stock",
    "gem_sug.col.mainstat": "Main Stat",
    "gem_sug.col.swap_only": "Swap Only",
    "gem_sug.col.hero_grind": "Hero Grind",
    "gem_sug.col.legend_grind": "Legend Grind",
    "gem_sug.col.hero_eff_after": "Eff after gem (Hero)",
    "gem_sug.col.legend_eff_after": "Eff after gem (Legend)",
    "gem_sug.col.hero_gain": "Hero Gain",
    "gem_sug.col.legend_gain": "Legend Gain",
    "gem_sug.filter_avail_label": "Gem Stock:",
    "gem_sug.filter_avail_have": "Available (≥1×)",
    "gem_sug.filter_avail_missing": "Not available (0×)",
    "gem_sug.inventory_unknown": "n/a",
    "gem_sug.inventory_none": "0×",
    "gem_sug.inventory_tooltip": (
        "Gem stock from JSON import (craft_stuff). "
        "n/a = not included in this export. "
        "Note: IDs may differ depending on game version."
    ),

    # -- Artifact overview ---------------------------------------
    "art_opt.col.type": "Type",
    "art_opt.col.quality": "Quality",
    "art_opt.col.level": "Level",
    "art_opt.col.slot": "Slot",
    "art_opt.col.mainstat": "Main stat",
    "art_opt.col.substats": "Substats",
    "art_opt.col.monster": "Monster",
    "art_opt.col.efficiency": "Efficiency",
    "art_opt.filter_reset": "Reset",
    "art_opt.search_placeholder": "Search rank, mainstat, monster…",
    "art_opt.type_attribute": "Attribute",
    "art_opt.type_type": "Type",
    "art_opt.hint_no_import": "Please import an account first.",
    "art_opt.hint_no_rows": "No artifacts found.",
    "art_opt.hint_no_filter_rows": "No artifacts match the selected filter.",
    "art_opt.count_filtered": "Artifacts: {shown} / {total}",
    "art_opt.center.fire": "Fire",
    "art_opt.center.water": "Water",
    "art_opt.center.wind": "Wind",
    "art_opt.center.light": "Light",
    "art_opt.center.dark": "Dark",
    "art_opt.center.attack": "Attack",
    "art_opt.center.defense": "Defense",
    "art_opt.center.hp": "HP",
    "art_opt.center.support": "Support",

    # -- Relic overview ------------------------------------------
    "relic_opt.col.id": "ID",
    "relic_opt.col.main_property": "Main Property",
    "relic_opt.col.unique_property": "Unique Property",
    "relic_opt.col.level": "Level",
    "relic_opt.col.durability": "Durability",
    "relic_opt.col.rank": "Rank",
    "relic_opt.col.engraved": "Engraved",
    "relic_opt.filter_main": "Main Property:",
    "relic_opt.filter_all": "All",
    "relic_opt.filter_reset": "Reset",
    "relic_opt.search_placeholder": "Search main property, unique property, monster…",
    "relic_opt.hint_no_import": "Please import an account first.",
    "relic_opt.hint_no_rows": "No relics found.",
    "relic_opt.hint_no_filter_rows": "No relics match the selected filter.",
    "relic_opt.count": "Relics: {n}",
    "relic_opt.count_filtered": "Relics: {shown} / {total}",
    "relic_opt.main.atk": "ATK%",
    "relic_opt.main.def": "DEF%",
    "relic_opt.main.hp": "HP%",
    "relic_opt.main.unknown": "Unknown",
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
    "relic_opt.dep.unknown": "stat",
    "relic_opt.unique.conquest": "DMG dealt +{amount}% per {n} {dep}",
    "relic_opt.unique.resolute": "DMG taken -{amount}% per {n} {dep}",
    "relic_opt.unique.valiant": "ATK +{amount}% per {n} {dep}",
    "relic_opt.unique.timeless": "DEF +{amount}% per {n} {dep}",
    "relic_opt.unique.primal": "MAX HP +{amount}% per {n} {dep}",
    "relic_opt.unique.restore": "HP Recovery/Shield +{amount}% per {n} MAX HP",
    "relic_opt.durability_fmt": "{cur}/3",
    "relic_opt.engraved_fmt": "{n} monsters",

    # -- Status / Validation -------------------------------------
    "status.siege_ready": "Click a portrait to pick a monster.",
    "status.wgb_ready": "Click a portrait to pick a monster.",
    "status.siege_taken": "Current defs loaded. Please check.",
    "status.rta_taken": "{count} active RTA monsters loaded.",
    "status.pass_progress": "{prefix}: pass {current}/{total}…",
    "status.community_trends_loaded": "Community builds loaded: {count} monsters.",
    "status.community_trends_none": "No community builds for this selection.",
    "status.community_trends_disabled": "Community builds are disabled.",
    "status.pref_runes_saved": "Preferred runes saved for {name}.",
    "status.pref_artifacts_saved": "Preferred artifacts saved for {name}.",

    # -- Validation Messages -------------------------------------
    "val.incomplete_team": "{label}: Team {team} is incomplete ({have}/{need}).",
    "val.duplicate_in_team": "{label}: Team {team} contains '{name}' twice.",
    "val.no_teams": "{label}: No teams selected.",
    "val.ok": "{label}: OK ({count} monsters).",
    "val.no_account": "No account loaded.",
    "val.duplicate_monster_wgb": "Monster '{name}' appears multiple times (GWB allows each monster only once).",
    "val.title_siege": "Siege check",
    "val.title_siege_ok": "Siege check OK",
    "val.title_wgb": "GWB check",
    "val.title_wgb_ok": "GWB check OK",
    "val.title_rta": "RTA check",
    "val.title_rta_ok": "RTA check OK",
    "val.set_invalid": "Invalid set combo for {unit}: none of the set options fit in 6 slots.",

    # -- Dialog Messages -----------------------------------------
    "dlg.team_needs_units_title": "Team needs units",
    "dlg.team_needs_units": "Please add at least one monster.",
    "dlg.load_import_first": "Please load an import first.",
    "dlg.load_import_and_team": "Please load an import and select a team first.",
    "dlg.validate_first": "Please check first.\n\n{msg}",
    "dlg.select_monsters_first": "Please select monsters first.",
    "dlg.duplicates_found": "Duplicate monsters found. Please check first.",
    "dlg.max_15_rta": "Maximum 25 monsters allowed.",
    "dlg.delete_confirm": "Really delete '{name}'?",
    "dlg.builds_saved_title": "Saved",
    "dlg.builds_saved": "Saved to {path}",
    "dlg.select_left": "Please select a monster on the left.",
    "dlg.no_result": "No result found.",
    "build.community_status_disabled": "Community builds: disabled (settings).",
    "build.community_status_not_loaded": "Community builds: not loaded yet.",
    "build.community_status_none": "Community builds: no data.",
    "build.community_status_active": "Community trend ({samples} builds, {confidence}% confidence) · Suggestions are purple.",
    "build.game_stat_suggestion": "Suggestions include in-game statistics and are shown in purple.",
    "build.community_status_saved": "Your own preferences are saved.",

    # -- Optimization result display -----------------------------
    "result.title_team": "Team optimization: {name}",
    "result.title_siege": "Optimizer",
    "result.title_wgb": "GWB Optimizer",
    "result.title_rta": "RTA Optimizer",
    "result.opt_running": "{mode} optimization running",
    "result.stats_heading": "Stats",
    "result.run_details": "Run details",
    "result.unavailable_item": "Missing from import ({id})",
    "card.eff": "Eff.",
    "card.eff_average": "Avg. eff.",
    "card.turn_order": "Turn order",
    "card.set_incomplete": "set incomplete, no bonus",
    "card.fold": "Fold",
    "card.unfold": "Show all details",
    "card.fold_all": "Fold all",
    "card.unfold_all": "Unfold all",
    "card.battle_values": "Values in battle (with lead)",
    "card.battle_values_tip": "Adds the leader skill, the SPD tower and the relic effect at battle start. Off: the values from the monster's profile.",
    "card.stats_with_lead": "In battle",
    "card.relic": "Relic",
    "card.relic_name": "+{level} {group} relic",
    "card.no_relic": "No relic engraved",
    "card.leader": "Their leader skill applies to this team.",
    "card.relic_battle_start": "Applies at battle start; currently reached: {pct}%",
    "card.relic_level": "{tier} · durability {cur}/3",
    "card.bonus": "Bonus",
    "card.sub_line": "{mains}  ·  Avg eff {eff}",
    "card.stats_breakdown": "Base + bonuses",
    "card.stats_switch": "Switch stat view: Total (as in the profile) · In battle (with lead, SPD tower and the relic effect at battle start) · Base + bonuses",
    "card.rune_slot": "Rune slot {slot}",
    "card.import_account": "Import your account to view your teams.",
    "card.no_current_team": "The import contains no Siege defenses.",
    "card.no_rta_team": "The import contains no equipped RTA monsters.",
    "card.no_saved_result": "There are no saved optimizations for this mode.",
    "tab.off_optimizer": "Off Optimizer",
    "off.title": "Off Optimizer",
    "off.builds_title": "Build Settings · Off Optimizer",
    "off.ready": "Ready. Pick monsters → Build Settings → Optimize.",
    "off.group_arena": "ARENA",
    "off.group_guild": "GUILD",
    "off.content_arena_off": "Arena Offense",
    "off.content_arena_def": "Arena Defense",
    "off.content_server_def": "Interserver Arena",
    "off.content_siege_off": "Siege Offense",
    "off.content_siege_def": "Siege Defense",
    "off.content_wgb_off": "WGB Offense",
    "off.teams": "{n} teams",
    "off.teams_one": "1 team",
    "off.teams_none": "No teams",
    "off.decks_empty": "No saved teams in the import. Pick the monsters below yourself.",
    "off.deck_loaded": "Deck {n} loaded: {names}",
    "off.need_unit": "Off Optimizer: please select at least one monster.",
    "off.label_strategy": "Strategy",
    "off.strategy_first_turn": "First Turn / Speed Tune",
    "off.strategy_boosted": "Boosted Damage",
    "off.strategy_second_turn": "Second Turn",
    "off.built": "{ok}/{total} monsters built",
    "off.not_built": "not built: {names}",
    "off.turn_ok": "turn order holds",
    "off.mirror_cut": "enemy mirror {name} moves before your team",
    "off.mirror_cut_accepted": "enemy mirror {name} moves first (accepted for Boosted Damage)",
    "off.second_turn_ok": "Second Turn holds",
    "off.second_turn_fail": "Second Turn not reached cleanly",
    "off.opening_title": "Simulated opening turns",
    "off.last_opening_title": "Opening turns from the last simulation",
    "off.opening_turn": "Tick {tick} · {side} {name} · ATB {atb}%",
    "off.side_off": "Off",
    "off.side_mirror": "Mirror",
    "off.details": "Technical details: {details}",
    "result.team_opt_running": "Team '{name}' optimization running",
    "result.avg_rune_eff": "Avg rune eff: <b>{eff}%</b>",
    "result.rune_projected": "Rune is only +{level} and is calculated as +15 (main stat {current} → {projected}).",
    "result.avg_rune_eff_none": "Avg rune eff: <b>–</b>",
    "result.compare_before_after": "Show before/after",
    "result.rune_changes": "Changed rune slots: {changes}",
    "result.rune_changes_none": "No runes swapped.",
    "result.opt_name": "{mode} optimization {ts}",

    # -- Saved optimization display names ------------------------
    "saved.opt_replace": " Optimization ",
    "saved.siege_opt": "Siege optimization",
    "saved.wgb_opt": "GWB Optimization",
    "saved.rta_opt": "RTA Optimization",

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

    # -- Artifact labels -----------------------------------------
    "artifact.attribute": "Attribute",
    "artifact.type": "Type",
    "artifact.no_rune": "No rune",
    "artifact.no_artifact": "No artifact",

    # -- Generic UI labels --------------------------------------
    "ui.artifact": "Artifact",
    "ui.artifacts_title": "Artifacts",
    "ui.rune_id": "Rune ID",
    "ui.artifact_id": "Artifact ID",
    "ui.focus": "Focus",
    "ui.current_on": "currently on: {owner}",
    "ui.slot": "Slot",
    "ui.main": "Main",
    "ui.any": "Any",
    "picker.clear": "Clear selection",
    "picker.remove": "Remove {name}",
    "ui.prefix": "Prefix",
    "ui.subs": "Subs",
    "ui.rolls": "Rolls {n}",
    "ui.class_short": "Cls.",

    # -- Update dialog -------------------------------------------
    "update.title": "Update available",
    "update.text": "New version available: {latest}\nInstalled: {current}",
    "update.open_release": "Open GitHub release now?",
    "update.auto_failed": "Update failed.",
    "update.wizard.step_info": "Info",
    "update.wizard.step_download": "Download",
    "update.wizard.step_done": "Done",
    "update.wizard.new_version": "New version: {latest}  (current: {current})",
    "update.wizard.release_notes": "Release Notes:",
    "update.wizard.downloading": "Downloading…",
    "update.wizard.installing": "Installing…",
    "update.wizard.closing_in": "App closes in {n} second(s)…",

    # -- Consent dialog ------------------------------------------
    "consent.title": "Data & Privacy",
    "consent.body": (
        "<b>Required data</b> – processed to provide and secure your license:<br>"
        "• License key (hashed) + device fingerprint (hashed) → license verification and device binding<br>"
        "• In-game name &amp; Wizard ID from your account file → identification for support requests<br>"
        "• Activation time &amp; last start → license status and abuse detection<br>"
        "<i>Storage: locally on your device &amp; Supabase (AWS eu-west-1, Ireland). "
        "Retention: as long as the license is active. Deletion on request.</i><br><br>"
        "<b>Optional statistics</b> – only with your consent:<br>"
        "• App version &amp; UI language → technical usage statistics, no identification<br>"
        "<i>Storage: Supabase (AWS eu-west-1, Ireland). Deletion at any time via Settings → Delete statistics data from server.</i><br><br>"
        "If you do not consent, the app continues to work normally. "
        "Only the required data will be processed. "
        "You can change your choice at any time in the settings."
    ),
    "consent.accept": "Allow optional statistics",
    "consent.decline": "Use required data only",
    "consent.privacy_policy": "Privacy Policy",
    "settings.consent_stats_label": "Store optional statistics (app version, language)",
    "settings.consent_stats_hint": "App version and UI language will be stored linked to your license.",
    "settings.consent_saved_on": "Statistics will be stored from now on.",
    "settings.consent_saved_off": "Statistics will no longer be stored.",
    "settings.consent_show_dialog": "Show privacy notice",
    "settings.consent_clear_stats": "Delete statistics data from server",
    "settings.consent_clear_stats_ok": "Statistics data has been deleted from the server.",
    "settings.consent_clear_stats_fail": "Deletion failed. Please try again.",
    "settings.export_my_data": "Download my stored data",
    "settings.export_my_data_ok": "File saved.",
    "settings.export_my_data_fail": "Export failed.",
    "settings.export_yes": "Yes",
    "settings.export_no": "No",
    "settings.export_title": "My stored data",
    "settings.export_generated": "Generated on",
    "settings.export_app_id": "App",
    "settings.export_section_license": "License",
    "settings.export_license_type": "License type",
    "settings.export_license_created": "License created on",
    "settings.export_license_expires": "License expires on",
    "settings.export_section_identity": "Identity",
    "settings.export_ingame_name": "In-game name",
    "settings.export_wizard_id": "Wizard ID",
    "settings.export_machine_fp": "Device fingerprint",
    "settings.export_section_timestamps": "Timestamps",
    "settings.export_activated_at": "Activated on",
    "settings.export_last_seen": "Last started",
    "settings.export_section_stats": "Optional statistics",
    "settings.export_app_version": "App version",
    "settings.export_language": "UI language",
    "settings.export_section_consent": "Privacy consent",
    "settings.export_consent_given": "Consent given",
    "settings.export_consent_at": "Consent given on",
    "settings.export_consent_version": "Consent version",
    "settings.export_section_cloud_lr": "Optimizer Runs (Cloud Learning)",
    "settings.export_cloud_lr_total": "Total",
    "settings.export_cloud_lr_by_kind": "By optimizer",
    "settings.export_cloud_lr_range": "Date range",
    "settings.export_section_cloud_build": "Build Preferences (Cloud)",
    "settings.export_cloud_build_total": "Total",
    "settings.export_cloud_build_by_mode": "By mode",
    "settings.export_cloud_build_units": "Distinct units",
    "settings.export_cloud_build_range": "Date range",
    "settings.export_cloud_unavailable": "No cloud learning data available.",

    # -- License dialog ------------------------------------------
    "license.title": "License Activation",
    "license.enter_key": "Please enter your serial key.",
    "license.trial_remaining": "Trial ({remaining} remaining)",
    "license.trial": "Trial",
    "license.days": "{n} days",
    "license.hours": "{n} hours",
    "license.minutes": "{n} minutes",
    "license.validating": "Validating license…",

    # -- Help dialog ---------------------------------------------
    "help.title": "Guide",
    "help.content": (
        "<h2 style='color:#76d4c3;'>SW Team Optimizer – Quick guide</h2>"
        "<table width='100%' cellspacing='0' cellpadding='0' style='border-collapse:collapse; margin:6px 0 14px 0;'>"
        "<tr>"
        "<td colspan='3' bgcolor='#16323a' style='padding:5px 10px; color:#76d4c3; font-weight:bold;'>"
        "Modes</td></tr><tr bgcolor='#202a33'><td style='padding:4px 10px; font-weight:bold;'>"
        "Siege</td><td style='padding:4px 10px;'>up to 10 defs × 3 monsters</td>"
        "<td style='padding:4px 10px; color:#8b9aa6;'>Current · Builder · Saved</td></tr>"
        "<tr bgcolor='#1a2229'><td style='padding:4px 10px; font-weight:bold;'>WGB</td>"
        "<td style='padding:4px 10px;'>5 defs × 3 monsters</td>"
        "<td style='padding:4px 10px; color:#8b9aa6;'>Builder · Saved</td></tr>"
        "<tr bgcolor='#202a33'><td style='padding:4px 10px; font-weight:bold;'>RTA</td>"
        "<td style='padding:4px 10px;'>up to 25 monsters</td>"
        "<td style='padding:4px 10px; color:#8b9aa6;'>Current · Builder · Saved</td></tr>"
        "<tr bgcolor='#1a2229'><td style='padding:4px 10px; font-weight:bold;'>Off optimizer</td>"
        "<td style='padding:4px 10px;'>single teams for Arena, Siege and WGB</td>"
        "<td style='padding:4px 10px; color:#8b9aa6;'>Builder · Saved</td></tr></table>"
        "<h3 style='color:#76d4c3; margin-top:14px;'>1 · Import your account</h3><p>Use <b>Import JSON</b>"
        " to load your SWEX export. For automatic imports, enable <b>SWTOAutoImport</b> in SWEX and log in to the game"
        " with SWEX running. SWTO imports the export automatically.</p>"
        "<p><b>Overview</b> shows rune and artifact efficiency. In the rune set distribution, choose a set and then"
        " a slot to see its main stats. <b>Monster collection</b> shows your monsters and their equipment.</p>"
        "<h3 style='color:#76d4c3; margin-top:14px;'>"
        "2 · Current defs</h3><p><b>Siege → Current</b>"
        " shows your in-game defs as cards. Hover runes, artifacts or the relic to see their values. <b>RTA → Current</b>"
        " shows your in-game RTA picks with a switchable SPD lead.</p>"
        "<h3 style='color:#76d4c3; margin-top:14px;'>3 · Teams in the builder</h3><p>"
        "Build teams in the <b>Builder</b> or load your in-game setup with <b>Load current …</b>"
        ". For RTA, use <b>Add</b> and drag &amp; drop the numbered cards to set the turn order. In the <b>Off Optimizer</b>, choose"
        " a tile (e.g. <b>Siege Offense</b>) and click your in-game team. The tile also decides which equipment and"
        " leader skills count.</p>"
        "<h3 style='color:#76d4c3; margin-top:14px;'>4 · Build Settings</h3><p>You can set the following for each monster:</p>"
        "<p>For monsters without your own preferences, SWTO loads suggestions in the background."
        " Purple chips and fields show which suggestions were applied.</p><ul><li><b>Sets</b>"
        " – multi-select for set 1 and 2. Set 3 only if set 1 and 2 are both 2-piece sets.</li><li>"
        "<b>Main stats</b> – slot 2/4/6, empty = any.</li><li><b>Artifacts</b>"
        " – main stat and up to 2 substats per artifact.</li><li><b>Min stats</b>"
        " – e.g. min 200 SPD. Relics are included. The slider next to it sets how important the stat is.</li><li><b>Rune priority</b>"
        " – switch to it on the left and drag the monsters: the lower number gets the best runes first.</li><li><b>Turn order</b>"
        " – the numbers show the order. Reorder by dragging or using the arrows next to the monsters."
        " The SPD tick next to the name sets the speed range for the selected mode.</li>"
        "</ul><h3 style='color:#76d4c3; margin-top:14px;'>5 · Optimize</h3><p>You can click <b>Optimize</b> right away."
        " With no set requirements, SWTO ranks completed sets using your runes, the monster's role and available recommendations."
        " Any requirements you entered still apply.</p><ul><li><b>Smart</b>"
        " – default, recommended for every mode.</li><li><b>Maximum</b>"
        " – optimizes all monsters together, takes longer.</li></ul>"
        "<h3 style='color:#76d4c3; margin-top:14px;'>6 · Save &amp; load</h3><p>"
        "Switch between teams and monsters in the results. When the original equipment is available, you can compare stats"
        " before and after. Use <b>Save</b> to keep the result under <b>Saved</b>.</p>"
        "<h3 style='color:#76d4c3; margin-top:14px;'>7 · Runes, artifacts &amp; relics</h3><p>"
        "In <b>Runes &amp; Artifacts</b>, filter your inventory, compare rune and artifact efficiency,"
        " and see which monsters have engraved relics. The blue text next to a substat shows the gem and grind it still needs"
        " for the maximum efficiency: Hero values when you sort by a Hero value, otherwise Legend.</p>"
        "<h3 style='color:#76d4c3; margin-top:14px;'>8 · Share in-game statistics</h3><p>In the game, go to"
        " <b>Monster Info → Statistics</b> and select runes or artifacts. The SWEX plugin captures the statistics."
        " In <b>Settings</b>, you can choose separately which aggregate values to share. Your account export stays on your device."
        " Confirmed collaboration counterparts can use the same statistics. Cloud learning for full licenses has its own setting.</p>"
        "<h3 style='color:#76d4c3; margin-top:14px;'>9 · Updates</h3><p>SWTO checks for app updates and changes to the monster"
        " and skill catalog in the background. You can also start both checks under <b>Settings → Updates</b>."
        " New catalog data takes effect the next time SWTO starts.</p>"
        "<h3 style='color:#76d4c3; margin-top:14px;'>Tips</h3><ul><li><b>Ctrl + mouse wheel</b>"
        " in the rune chart changes the number of top runes.</li><li>"
        "Hover a data point to see the rune's subs and grinds.</li><li>"
        "Substats swapped by <span style='color:#76d4c3'><b>gem</b></span> are highlighted.</li>"
        "<li>Tabs can be reordered by drag &amp; drop.</li></ul>"
    ),

    # -- Optimizer messages --------------------------------------
    "opt.slot_no_runes": "Slot {slot}: no runes in pool.",
    "opt.no_attr_artifact": "No attribute artifact (type 1) in pool.",
    "opt.no_type_artifact": "No type artifact (type 2) in pool.",
    "opt.no_builds": "No builds available.",
    "opt.feasible": "Build is fundamentally feasible with available runes/artifacts.",
    "opt.mainstat_missing": "Build '{name}': Slot {slot} mainstat {allowed} not available.",
    "opt.no_artifact_match": (
        "Build '{name}': no matching artifact for "
        "{kind} (Focus={focus}, Subs={subs})."
    ),
    "opt.set_too_many": "Build '{name}': Set option {opt} requires {pieces} pieces (>6).",
    "opt.set_not_enough": "Build '{name}': Set {set_id} needs {pieces}, available {avail}.",
    "opt.infeasible": "Not feasible: pool and build requirements don't fit together.",
    "opt.not_feasible": "Not feasible: {detail}",
    "opt.diag_spd_bounds_conflict": "Combat SPD conflict: minimum {min} is greater than maximum {max}.",
    "opt.diag_min_spd_unreachable": "Min SPD not reachable: required ≥ {min}, at most {max} possible.",
    "opt.diag_spd_cap_unreachable": "SPD cap not reachable: required ≤ {max}, at least {min} unavoidable.",
    "opt.diag_build_spd_conflict": "Build '{name}': SPD settings contradict each other ({lo}..{hi}).",
    "opt.diag_build_spd_out_of_range": "Build '{name}': required SPD range {lo}..{hi} is outside the possible range {min}..{max}.",
    "opt.diag_build_min_stat": "Build '{name}': minimum {stat} ≥ {target} not reachable (at most {max} possible).",
    "opt.lock_rune_unavailable": "Lock violated: rune {rune} is not available for slot {slot}.",
    "opt.lock_artifact_unavailable": "Lock violated: artifact {artifact} is not available for type {type}.",
    "opt.diag_generic": "Requirements can't be met (min stats, SPD tick, turn order or locks).",
    "opt.blocked_by": "{constraint} cannot be reached – without it the build would be feasible.",
    "opt.constraint_min_stat": "Minimum {stat} ≥ {value}",
    "opt.constraint_spd_tick": "SPD tick",
    "opt.constraint_spd_cap": "Turn order limit SPD ≤ {value} (must be slower than the units before it)",
    "opt.constraint_spd_floor": "SPD floor ≥ {value}",
    "opt.internal_no_rune": "Internal error: Slot {slot} no rune.",
    "opt.internal_no_artifact": "Internal error: Artifact type {art_type} missing.",
    "opt.no_units": "No monsters.",
    "opt.ok": "OK",
    "opt.cancelled": "Optimization cancelled.",
    "opt.progress.step_prep": "Preparation",
    "opt.progress.step_run": "Optimization",
    "opt.progress.step_defense": "Defense",
    "opt.progress.step_offense": "Offense Teams",
    "opt.partial_fail": "Done, but at least one monster could not be built.",
    "opt.smart_done": "{prefix} Smart: {passes}/{total} solver passes over {runes} runes in {seconds}s.",
    "opt.stable_solution": "stable solution without further improvement",
    "opt.no_improvement": "no improvement in the last passes",
    "opt.multi_pass": (
        "{prefix} Multi-pass active: best result from {used} "
        "passes (pass {pass_idx})."
    ),
    "opt.multi_pass_early": (
        "{prefix} Multi-pass active: best result from {used} of {planned} "
        "planned passes (pass {pass_idx}); stopped early "
        "({reason})."
    ),

    # -- Update service messages ---------------------------------
    "svc.no_repo": "No GitHub repo configured (github_repo missing).",
    "svc.no_version": "No release-ready app_version value set.",
    "svc.check_failed": "Update check failed: {detail}",
    "svc.invalid_response": "Update check: invalid API response.",
    "svc.unexpected_format": "Update check: unexpected data format.",
    "svc.no_asset": "No suitable download asset found in release.",
    "svc.download_http_fail": "Download failed (HTTP {status}).",
    "svc.download_failed": "Download failed: {detail}",
    "svc.download_ok": "Update downloaded successfully.",
    "svc.auto_zip_only_frozen": "ZIP update is only available in the packaged desktop_app.",
    "svc.auto_install_dir_missing": "Install directory not found.",
    "svc.auto_exe_missing": "Current executable not found.",
    "svc.auto_install_failed": "Automatic install failed: {detail}",
    "svc.auto_relaunch_failed": "Update installed, but relaunch failed: {detail}",
    "svc.auto_zip_installed": "Update installed. Restarting desktop_app.",
    "svc.auto_installer_failed": "Could not launch installer: {detail}",
    "svc.auto_installer_started": "Windows Setup has started.",
    "svc.auto_updater_launch_failed": "Could not launch updater: {detail}",
    "svc.auto_updater_state_invalid": "Updater start failed: {detail}",

    # -- License service messages --------------------------------
    "lic.invalid_response": "Invalid server response ({status}).",
    "lic.server_error": "Server error ({status}).",
    "lic.activation_failed": "Activation failed.",
    "lic.activated": "License activated.",
    "lic.check_failed": "License check failed.",
    "lic.valid": "License valid.",
    "lic.valid_cached": "License temporarily verified from local cache.",
    "lic.no_key": "No key entered.",
    "lic.network_error": "Network error during license check: {detail}",
    "lic.not_configured": "License server not configured (license_config.json missing/incomplete).",

    # -- Overview widget -----------------------------------------
    "overview.monsters": "Monsters",
    "overview.runes": "Runes",
    "overview.artifacts": "Artifacts",
    "overview.rune_eff": "Rune eff",
    "overview.attr_art_eff": "Attribute artifact eff",
    "overview.type_art_eff": "Type artifact eff",
    "overview.best_rune": "Best Rune",
    "overview.set_eff": "{name} eff",
    "overview.sub_collected": "Collected & analyzed",
    "overview.sub_rune_eff": "Rune Efficiency up to {pct}%",
    "overview.sub_best_rune": "Efficiency Score",
    "overview.sub_set_eff": "Top-tier set efficiency",
    "overview.chart_top_label": "Top runes in chart:",
    "overview.rune_set_filter_label": "Set Filter:",
    "overview.filter_all_sets": "All Sets",
    "overview.rune_eff_chart": "Rune Efficiency (Top {n})",
    "overview.set_dist_chart": "Rune Set Distribution",
    "overview.set_slot_dist_chart": "Slot Distribution - {name}",
    "overview.slot_mainstat_dist_chart": "Main Stat Distribution - {name} - Slot {slot}",
    "overview.drill_center_sets": "All Sets",
    "overview.drill_center_count": "{count} Runes",
    "overview.drill_hint_sets": "Click a set to see its slots",
    "overview.drill_hint_slots": "Click a slot to see its main stats",
    "overview.set_eff_chart": "Important Sets Efficiency (Top {n})",
    "overview.art_eff_chart": "Artifact Efficiency (Top {n})",
    "overview.rune_pool_dist_chart": "Rune Pool Distribution",
    "overview.artifact_pool_dist_chart": "Artifact Pool Distribution",
    "overview.quality_legend": "Legend",
    "overview.quality_hero": "Hero",
    "overview.quality_rare": "Rare",
    "overview.quality_magic": "Magic",
    "overview.quality_normal": "Normal",
    "overview.quality_other": "Other",
    "overview.axis_count": "Rank",
    "overview.axis_eff": "Efficiency (%)",
    "overview.series_current": "Current",
    "overview.series_hero_max": "Hero max",
    "overview.series_legend_max": "Legend max",
    "overview.series_attr_art": "Attribute Artifact",
    "overview.series_type_art": "Type Artifact",
    "overview.other": "Other ({count})",
    "overview.other_sets": "Other Sets",
    "overview.rank": "Rank #{idx}",
    "overview.efficiency": "Efficiency",
    "overview.quality": "Quality",
    "overview.current_eff": "Current: {eff}%",
    "overview.hero_max": "Hero max (Grind/Gem): {eff}%",
    "overview.legend_max": "Legend max (Grind/Gem): {eff}%",
    "tooltip.ancient": "Ancient",
    "overview.slot_left": "Left",
    "overview.slot_right": "Right",
    "overview.mainstat": "Main stat:",

    # -- Monster collection --------------------------------------
    "collection.no_import": "Please import an account first.",
    "collection.search": "Search monsters…",
    "collection.sort.nat": "Sort: nat ★",
    "collection.sort.name": "Sort: name",
    "collection.sort.element": "Sort: element",
    "collection.sort.skillups": "Sort: missing skill-ups",
    "collection.sort.newest": "Sort: newest first",
    "collection.count": "{shown} / {total} monsters",
    "collection.missing_total": "{n} skill-ups missing",
    "collection.no_match": "No monsters match these filters.",
    "collection.reset": "Reset filters",
    "collection.elem.fire": "Fire",
    "collection.elem.water": "Water",
    "collection.elem.wind": "Wind",
    "collection.elem.light": "Light",
    "collection.elem.dark": "Dark",
    "collection.none": "No entries.",
    "collection.filter_missing_skillups": "Missing skill-ups",
    "collection.skill_level": "{current} / {max}",
    "collection.skill_max": "MAX",
    "collection.detail_skills": "Skills",
    "collection.detail_runes": "Runes",
    "collection.detail_tab_pve": "PvE",
    "collection.detail_tab_siege": "Siege",
    "collection.detail_tab_rta": "RTA",
    "collection.detail_slot": "S{n}",
    "collection.detail_rune_empty": "empty",
    "collection.detail_team_memberships": "Teams",
    "collection.detail_form_title": "Form {index}",

    # -- RTA overview --------------------------------------------
    "rta.spd_lead": "<b>SPD Lead:</b>",
    "rta.no_lead": "No lead",

    # -- Siege cards ---------------------------------------------
    "card.focus": "Focus:",
    "card.defense": "Def {n}",

    # -- RTA validation messages ---------------------------------
    "rta.no_monsters": "RTA: No monsters selected.",
    "rta.duplicate": "RTA: '{name}' is selected twice.",
    "rta.ok": "RTA: OK ({count} monsters).",

    # -- Tabs (Settings) -----------------------------------------
    "tab.settings": "Settings",

    # -- Settings tab --------------------------------------------
    "settings.group_account": "Account / JSON Import",
    "settings.group_license": "License Management",
    "settings.group_cloud": "Cloud && Community",  # && = literal & in QGroupBox titles
    "settings.group_appearance": "Appearance",
    "settings.group_data": "Data Management",
    "settings.group_updates": "Updates",
    "settings.group_about": "About",
    "settings.about_privacy_policy": "Privacy Policy",

    "settings.btn_import": "Import JSON…",
    "settings.btn_clear_snapshot": "Clear Snapshot",
    "settings.label_import_status": "Current: {source}",
    "settings.label_import_date": "Imported: {date}",
    "settings.label_no_import": "No import loaded.",

    "settings.label_license_type": "License: {type}",
    "settings.label_license_type_trial": "Trial ({remaining} remaining)",
    "settings.label_license_type_full": "Full",
    "settings.label_license_key": "Key: {license_key}",
    "settings.license_key_click_hint": "Click the key to copy it.",
    "settings.license_key_copied": "License key copied to clipboard.",
    "settings.label_no_license": "No license active.",
    "settings.license_activated": "License activated successfully.",
    "settings.license_activation_failed": "Activation failed: {message}",
    "settings.cloud_learning_optin": "Enable cloud learning (share data online to improve)",
    "settings.cloud_learning_optin_hint": "Full license only: if disabled, learning remains fully local.",
    "settings.share_rune_stats": "Share in-game rune statistics",
    "settings.share_artifact_stats": "Share in-game artifact statistics",
    "settings.share_rune_stats_hint": "Shares the aggregate statistics SWEX receives from Monster Info with the shared catalog. Your game profile stays on your device.",
    "settings.cloud_learning_optin_unavailable": "Cloud learning is available for full licenses only.",
    "settings.cloud_learning_saved_on": "Cloud learning enabled.",
    "settings.cloud_learning_saved_off": "Cloud learning disabled (local only).",
    "settings.desktop_mobile_sync_optin": "Enable desktop-to-mobile sync (mobile view)",
    "settings.desktop_mobile_sync_optin_hint": "Full license only: when disabled, desktop optimizations are not synced to mobile.",
    "settings.desktop_mobile_sync_optin_unavailable": "Desktop-to-mobile sync is available for full licenses only.",
    "settings.desktop_mobile_sync_saved_on": "Desktop-to-mobile sync enabled.",
    "settings.desktop_mobile_sync_saved_off": "Desktop-to-mobile sync disabled.",
    "settings.btn_release_mobile_device": "Release Mobile Device",
    "settings.release_mobile_unavailable": "Releasing a mobile device is available for full licenses only.",
    "settings.release_mobile_in_progress": "Releasing mobile device binding…",
    "settings.release_mobile_success": (
        "Mobile devices released (devices: {devices}, activations: {activations}, sessions: {sessions})."
    ),
    "settings.release_mobile_no_device": "No additional mobile device found.",
    "settings.release_mobile_failed": "Mobile device binding could not be released.",
    "settings.release_mobile_failed_reason": "Mobile device binding could not be released: {reason}",
    "settings.confirm_release_mobile_device": (
        "Release the old mobile device for this license?\n\n"
        "This allows linking a new phone with the same key again."
    ),
    "settings.confirm_release_mobile_device_second": (
        "Final confirmation:\n\n"
        "Existing mobile activations/sessions for this license will be removed.\n"
        "Continue?"
    ),
    "settings.community_trends_optin": "Apply community build trends (load sets/mainstats/artifacts)",
    "settings.community_trends_optin_hint": "Full license only: uses community trends as additional build preselection.",
    "settings.community_trends_requires_cloud": "Community build trends require cloud learning to be enabled.",
    "settings.community_trends_optin_unavailable": "Community build trends are available for full licenses only.",
    "settings.community_trends_saved_on": "Community build trends enabled.",
    "settings.community_trends_saved_off": "Community build trends disabled.",
    "settings.community_set_limit_label": "Apply set combos:",
    "settings.community_mainstat_limit_label": "Apply mainstats:",
    "settings.community_art_substat_limit_label": "Apply artifact substats:",
    "settings.community_limits_hint": "Defines how many top community suggestions are applied (sets/mainstats 1-3, artifact substats 1-2).",
    "settings.community_set_limit_saved": "Community set selection: Top {n}.",
    "settings.community_mainstat_limit_saved": "Community mainstat selection: Top {n}.",
    "settings.community_art_substat_limit_saved": "Community artifact substats: Top {n}.",
    "settings.top_n_option": "Top {n}",
    "settings.btn_delete_cloud_data": "Delete All Cloud Data",
    "settings.cloud_delete_unavailable": "Deleting cloud data is available for full licenses only.",
    "settings.cloud_delete_in_progress": "Deleting cloud data…",
    "settings.cloud_delete_success": "Cloud data deleted (learning runs: {learning_runs}, build events: {build_events}).",
    "settings.cloud_delete_failed": "Cloud data could not be deleted.",
    "settings.cloud_delete_failed_reason": "Cloud data could not be deleted: {reason}",
    "settings.confirm_delete_cloud_data": (
        "Really delete ALL cloud data for this license?\n\n"
        "This permanently removes your uploaded learning runs and community build events from the server.\n"
        "This action cannot be undone."
    ),
    "settings.confirm_delete_cloud_data_second": (
        "Final confirmation:\n\n"
        "Your cloud data will be permanently deleted and cannot be restored on any device.\n"
        "Continue?"
    ),

    "settings.label_language": "Language:",

    "settings.label_theme": "UI Theme:",
    "settings.extra_info_optin": "Show extra info (progress/debug details)",
    "settings.extra_info_saved_on": "Extra info enabled.",
    "settings.extra_info_saved_off": "Extra info disabled.",
    "settings.theme_applied": "Theme applied. Some views update on next data load.",

    "settings.btn_reset_presets": "Reset Build Presets",
    "settings.btn_clear_optimizations": "Clear Saved Optimizations",
    "settings.btn_clear_teams": "Clear Teams",
    "settings.broken_set_exclude_label": "Exclude sets for broken slots:",
    "settings.broken_set_exclude_placeholder": "e.g. Violent, Will",
    "settings.broken_set_exclude_hint": (
        "If a build uses partial set options (e.g. Swift + broken), these sets are blocked "
        "for broken slots so they remain available for other builds."
    ),
    "settings.broken_set_exclude_saved": "Broken-slot excluded sets saved: {sets}",
    "settings.broken_set_exclude_saved_with_unknown": (
        "Saved. Unknown set tokens ignored: {unknown}"
    ),
    "settings.confirm_reset_presets": "Really reset all build presets to defaults?",
    "settings.confirm_clear_optimizations": "Really delete all saved optimizations?",
    "settings.confirm_clear_teams": "Really delete all teams?",
    "settings.confirm_clear_snapshot": "Delete the imported account and any queued SWEX export from SWTO?",
    "settings.inbox_clear_failed": "The account snapshot was deleted. The file in the SWEX inbox could not be deleted.",
    "settings.confirm_title": "Confirm",
    "settings.data_cleared": "{name} cleared.",

    "settings.btn_check_update": "Check for Updates",
    "settings.label_version": "Version: {version}",
    "settings.update_checking": "Checking for updates…",
    "settings.update_no_update": "You are on the latest version ({version}).",
    "settings.update_error": "Update check failed.",

    "settings.about_version": "App Version: {version}",
    "settings.about_license": "License: {type}",
    "settings.about_creator": "Creator: {name}",
    "settings.about_discord": "Discord: {handle}",
    "settings.btn_open_discord_dm": "Open Discord DM",
    "settings.btn_report_bug": "Report a Bug",
    "settings.bug_report_title": "Report a Bug",
    "settings.bug_report_hint": "Describe the bug (e.g. typo, wrong text, wrong translation):",
    "settings.bug_report_open": "Open as GitHub Issue",
    "settings.discord_opened": "Discord opened. Send a DM to {handle}.",
    "settings.discord_open_failed": "Could not open Discord. Contact: {handle}",
    "settings.about_open_source": (
        "Open source: "
        "<a href='https://www.qt.io/'>PySide6 (Qt)</a>, "
        "<a href='https://developers.google.com/optimization'>OR-Tools</a>, "
        "<a href='https://requests.readthedocs.io/'>Requests</a>"
    ),
    "settings.about_data_sources": (
        "Data sources: "
        "<a href='https://swarfarm.com/api/'>Swarfarm API</a> "
        "(monsters, skills, skill icons)."
    ),
    "settings.about_data_dir": "Data Directory: {path}",
    "settings.about_com2us": (
        "Summoners War, all monsters, icons and game content are property of "
        "<a href='https://www.com2us.com/'>Com2uS</a>. "
        "This tool is an unofficial third-party project and is not affiliated with Com2uS."
    ),

    # -- Farming Priority ----------------------------------------
    "tab.farming_priority": "Farming Priority",
    "farming.btn_refresh": "Refresh",
    "farming.no_runes": "No runes found in this account.",
    "farming.top_no_data": "No farming recommendation available yet.",
    "farming.summary_sets": "{sets} sets analyzed | {runes} runes | Avg Eff {eff}% | Avg Hero gain +{gain}%",
    "farming.sets_header": "Rune Sets (account-wide)",
    "farming.col_set": "Set",
    "farming.col_count": "Runes",
    "farming.col_eff": "Avg Eff",
    "farming.col_hero_max": "Avg Hero Max",
    "farming.col_potential": "Potential",
    "farming.col_recommendation": "Recommendation",
    "farming.reco_grinds": "Farm grinds/gems first ({dungeon})",
    "farming.reco_farm_set": "Farm this set dungeon ({dungeon})",
    "farming.reco_intangible": "Intangible is not directly farmable (drops from all rune dungeons)",
    "farming.reco_ok": "Good for now",
    "farming.artifacts_summary": "Artifacts: {count} analyzed | Avg Eff {eff}% (Attr {eff_t1}% | Type {eff_t2}%) | {recommendation}",
    "farming.artifacts_no_data": "Artifacts: no data available.",
    "farming.artifacts_farm": "farm artifacts",
    "farming.artifacts_ok": "artifact quality is okay",
    "farming.top_grinds": "Top priority: Grind/Gem farming ({dungeon}) - {set_name} has +{gain}% avg Hero potential.",
    "farming.top_artifacts": "Top priority: Artifact farming ({dungeon}) - avg artifact efficiency is only {eff}%.",
    "farming.top_set": "Top priority: Farm {dungeon} - {set_name} is your weakest set at {eff}% avg efficiency.",
    "farming.dungeon_overview_header": "Dungeon Farming Overview",
    "farming.dungeon_overview_header_count": "Dungeon Farming Overview ({count})",
    "farming.artifacts_header": "Artifact Status",
    "farming.artifacts_attr": "Attribute artifact eff",
    "farming.artifacts_type": "Type artifact eff",
    "farming.artifacts_reco": "Recommendation: {recommendation}",
    "farming.dungeon_note_sets": "{sets} sets | {runes} runes",
    "farming.dungeon_note_grinds": "avg grind/gem potential +{gain}%",
    "farming.dungeon_note_artifacts": "{count} artifacts analyzed",
    "farming.dungeon_component_quality": "Current quality",
    "farming.dungeon_component_potential": "Currently grindable potential",
    "farming.raid_breakdown": "Raid check",
    "farming.raid_missing": "missing grinds",
    "farming.raid_missing_value": "missing grind value",
    "farming.raid_one_missing": "Only 1 grind to Hero max: {count}",
    "farming.dungeon_giants": "Giants",
    "farming.dungeon_dragons": "Dragons",
    "farming.dungeon_necro": "Necropolis",
    "farming.dungeon_spiritual": "Spiritual Realm",
    "farming.dungeon_steel": "Steel Fortress",
    "farming.dungeon_rift": "Rift Dungeon",
    "farming.dungeon_punisher": "Punisher Crypt",
    "farming.dungeon_raid": "Rift Raid",
    "farming.dungeon_artifacts": "Steel Fortress / Punisher's Crypt",
    "farming.dungeon_unknown": "Unknown Dungeon",
}
