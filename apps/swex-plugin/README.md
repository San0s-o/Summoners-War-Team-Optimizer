# SWEX-Plugin für den automatischen SWTO-Import

Das Plugin legt das eigene Profil nach einem vollständigen Login als normale SWEX-JSON ab. SWTO übernimmt jeweils den letzten vollständigen Export.

## Installation

1. `swto-auto-import.asar` in den Unterordner `plugins` des in SWEX eingestellten Dateipfads legen.
2. SWEX neu starten und das Plugin `SWTOAutoImport` aktivieren.
3. SWTO starten und sich im Spiel anmelden. Eine SWTO-Version mit automatischem Import liest den Export selbstständig ein.

Nach dem Import zeigt SWTO **Account vom SWEX-Plugin übernommen** an. Der FullLogger kann für den Account-Import und für die Statistiken ausgeschaltet bleiben.

Standardpfad unter Windows ist `%LOCALAPPDATA%\SWTO\swex-inbox\account.json`. Auch SWTO aus dem Quellcode liest standardmäßig aus diesem Posteingang und führt seinen eigenen Snapshot. Bei einem eigenen `SWOT_DATA_DIR` muss **SWTO inbox folder** in SWEX auf den Unterordner `swex-inbox` dieses Verzeichnisses zeigen. Das Plugin speichert das Profil lokal und nutzt die von SWEX bereitgestellten Login-Ereignisse.

Beim Öffnen der normalen Runenstatistik im Spiel speichert das Plugin zusätzlich Set-Kombinationen sowie Haupt- und Nebenwerte unter `swex-inbox\rune-stats`. SWTO berücksichtigt die Set-Häufigkeiten bei der nächsten Optimierung ohne vorgegebene Sets und behält sie für weitere Sitzungen. Im Login-Export fehlen diese Statistiken. Für weitere Monster kommen Daten hinzu, sobald das Spiel die Statistik selbst abruft und SWEX die Antwort erhält.

Unter **Monster-Info → Statistiken** kannst du im Spiel auch **Artefakte** auswählen. Das Plugin speichert dann die Häufigkeiten der Haupt- und Nebenwerte für Attribut- und Typ-Artefakte unter `swex-inbox\artifact-stats`.

Unter **Einstellungen** kannst du **Runenstatistiken aus dem Spiel teilen** und **Artefaktstatistiken aus dem Spiel teilen** einzeln aktivieren. SWTO meldet neue Werte über die bestehende App-Sitzung an den jeweiligen Katalog. Im Katalog landen Monster-ID, Spielserver, Zeitpunkt und aggregierte Werte. SWTO lädt die Statistiken im Hintergrund, bevorzugt den eigenen Spielserver und verwendet den zuletzt abgerufenen Stand auch offline.

Beide Kataloge verwenden dieselbe Supabase-Instanz. Die Schemata stehen in [rune_stat_catalog.sql](../../supabase/sql/rune_stat_catalog.sql) und [artifact_stat_catalog.sql](../../supabase/sql/artifact_stat_catalog.sql).

Bestätigte Collab-Versionen und ihre Summoners-War-Gegenstücke können auf dieselbe Statistik zurückgreifen. SWTO bevorzugt Treffer vom eigenen Spielserver und danach den neuesten Stand. Bei Monstern ohne eigene Vorgaben laden die Build-Einstellungen automatisch verfügbare Vorschläge und markieren diese violett.

## Paket bauen

Die folgenden Befehle im Hauptverzeichnis des Repositorys ausführen. Für das Packen wird Node.js 24 benötigt.

```powershell
node --test apps/swex-plugin/test/plugin.test.js
New-Item -ItemType Directory -Force dist
npx --yes @electron/asar@4.3.4 pack apps/swex-plugin/plugin dist/swto-auto-import.asar
npx --yes @electron/asar@4.3.4 list dist/swto-auto-import.asar
```

[SWEX-Plugin-Dokumentation](https://github.com/Xzandro/sw-exporter#developing-plugins)
