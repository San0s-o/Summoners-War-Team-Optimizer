# SWTO – Summoners War Team Optimizer

Runen-Optimierer und Team-Builder für Summoners War. Verteilt Runen und Artefakte auf deine Monster für Siege, World Guild Battle, RTA und Angriffsteams für Arena, Belagerung und WGK.

---

## Features

| Bereich | Beschreibung |
|---|---|
| **Account-Import** | SWEX-Export manuell als JSON laden oder beim Spiel-Login automatisch übernehmen |
| **Übersicht** | Account-Statistiken, Runen-Effizienz-Diagramme, Set-Verteilung, Artefakt-Übersicht |
| **Siege Builder** | Bis zu 10 Verteidigungsteams (je 3 Monster) auswählen, konfigurieren und optimieren |
| **WGB Builder** | 5 Verteidigungsteams (je 3 Monster) für World Guild Battle |
| **RTA Builder** | Bis zu 25 Monster per Drag & Drop in beliebiger Reihenfolge – mit aktuellem RTA-Snapshot |
| **Off-Optimierer** | Angriffsteams zusammenstellen, gespeicherte Ingame-Decks übernehmen und die Zugreihenfolge simulieren |
| **Runen & Artefakte** | Runen (ab +12), Artefakte und Relikte filtern und vergleichen, mit den fehlenden Gems und Grinds bis zur Max-Effizienz |
| **Build-Einstellungen** | Sets, Hauptwerte, Artefakt-Vorgaben, Mindestwerte und Zugreihenfolge festlegen |
| **Runen-Optimierung** | Automatische Zuweisung via Constraint Solver, inkl. Artefakt-Zuweisung |
| **Cloud Learning (Full)** | Full-Lizenzen können anonymisierte Lernmetriken und Build-Präferenzen teilen; daraus werden globale Trends geladen |
| **Optimierungen speichern** | Ergebnisse werden gespeichert und können jederzeit eingesehen und verglichen werden |

---

## Tab-Übersicht

Die Seitenleiste führt zu den Bereichen der App. Die Team-Modi haben Unterseiten für **Aktuell**, **Builder** oder **Gespeichert**.

| Gruppen-Tab | Unter-Tabs | Inhalt |
|---|---|---|
| **Übersicht** | – | Statistiken, Diagramme, Set-Verteilung |
| **Siege** | Aktuell · Builder · Gespeichert | Ingame-Siege-Defs anzeigen, eigene konfigurieren, Ergebnisse ansehen |
| **World Guild Battle** | Builder · Gespeichert | WGB-Teams konfigurieren und Ergebnisse ansehen |
| **RTA** | Aktuell · Builder · Gespeichert | Ingame-RTA-Auswahl anzeigen, eine eigene Liste erstellen und Ergebnisse ansehen |
| **Off-Optimierer** | Builder · Gespeichert | Angriffsteams für Arena, Belagerung und WGK konfigurieren und Ergebnisse ansehen |
| **Runen & Artefakte** | Runen · Artefakte · Relikte · Farming-Prio | Ausrüstung filtern und Effizienz oder Farming-Potenzial prüfen |
| **Monstersammlung** | – | Monster und ihre Ausrüstung anzeigen |
| **Einstellungen** | – | Import, Lizenz, Sprache, Datenverwaltung, Updates |

---

## Kurzanleitung

### 1. Account importieren

Exportiere deinen Summoners War Account als JSON (z.B. via SWEX) und importiere die Datei über den **Einstellungen**-Tab oder direkt über den Import-Button.

Mit dem optionalen [SWEX-Plugin](apps/swex-plugin/README.md) übernimmt SWTO einen vollständigen Account-Export nach dem Login automatisch aus einem lokalen Ordner. Das Plugin wird in SWEX aktiviert.

Der Monster- und Skillkatalog wird nach dem App-Start im Hintergrund geprüft. Unter **Einstellungen → Über & Updates** kannst du die Prüfung direkt starten. Ein neuer Datenstand wird beim nächsten App-Start verwendet. Der GitHub-Workflow [Publish monster catalog](.github/workflows/monster-catalog.yml) aktualisiert das separate Datenpaket täglich und lässt sich auch manuell auslösen. Er startet den kostenlosen Standard-Runner nur in einem öffentlichen Repository. In privaten oder internen Repositorys wird der Job übersprungen.

Das Datenpaket lässt sich mit `requests` und `tqdm` auch lokal in PowerShell erstellen.

```powershell
$env:PYTHONPATH = 'apps/desktop/src'
python -m desktop_app.tools.publish_monster_catalog --out catalog
```

Die App lädt `monster-catalog.json.gz` und `monster-catalog.sha256` aus dem öffentlichen Vorabrelease `monster-data-v1`. Beide Dateien können dort gemeinsam hochgeladen werden. Wenn das Datenpaket fehlt, verwendet die App den vorhandenen lokalen Katalog.

### 2. Übersicht prüfen

Im Tab **Übersicht** siehst du:
- Anzahl Monster, Runen und Artefakte, ihre Ø-Effizienz und deine beste Rune
- Runen-Effizienz-Diagramm mit Hover-Details (Strg+Scrollen ändert die Top-N-Anzeige)
- Runen-Sets mit Anzahl und Ø-Effizienz; ein Klick führt vom Set zum Slot und zu den Hauptwerten und filtert das Diagramm
- Artefakt-Effizienz

### 3. Aktuelle Aufstellungen ansehen

- **Siege → Aktuell** – Deine aktuell angelegten Siege-Defs als Karten. Werte von Runen, Artefakten und Relikt stehen im Tooltip.
- **RTA → Aktuell** – Deine Ingame-RTA-Auswahl mit Speed-Lead-Umschalter

### 4. Teams zusammenstellen

Wechsle zum **Builder**-Unter-Tab des gewünschten Modus:

**Siege Builder** (`Siege → Builder`)
- Bis zu 10 Verteidigungen mit je 3 Monstern
- Slot 1 bestimmt den Leader-Skill des Teams
- **Aktuelle Siege-Defs übernehmen** lädt die Ingame-Aufstellung.
- **Ausrüstung pausierter Defs sperren** hält deren Runen und Artefakte aus dem verfügbaren Pool heraus.

**WGB Builder** (`World Guild Battle → Builder`)
- 5 Verteidigungen mit je 3 Monstern
- Slot 1 bestimmt den Leader-Skill

**RTA Builder** (`RTA → Builder`)
- Bis zu 25 Monster als nummerierte Karten. Die Zugreihenfolge läuft von links nach rechts und lässt sich per Drag & Drop ändern.
- **Aktuelle RTA Monster übernehmen** – lädt die Ingame-Aufstellung

**Off-Optimierer** (`Off-Optimierer → Builder`)
- Wähle eine Kachel: Arena Offense, Arena Defense, Interserver-Arena, Siege Offense, Siege Defense oder WGB Offense. Sie legt fest, welche Ausrüstung und Leader-Skills zählen. Vier Monster wählen automatisch eine Arena-Kachel.
- Darunter erscheinen deine Ingame-Teams aus dem Export. Ein Klick lädt ein Team in die Slots; alternativ suchst du die Monster dort selbst.
- Mit **Optimieren** startest du direkt. Wenn ein Monster mit den gewählten Vorgaben nicht gebaut werden kann, zeigt das Ergebnis den Grund.
- Die Simulation zeigt die ersten Züge. Gespeicherte Ergebnisse findest du unter **Gespeichert**.

### 5. Build-Einstellungen

Du kannst direkt auf **Optimieren** klicken. Ohne Set-Vorgaben bewertet SWTO vollständige Sets anhand deiner verfügbaren Runen, der Monsterrolle, vorhandener Empfehlungen und bereits ausgerüsteter Sets. Eigene Set-Vorgaben gelten weiterhin.

Mit **Build-Einstellungen** legst du Vorgaben pro Monster fest.

| Einstellung | Beschreibung |
|---|---|
| **Set 1 / Set 2** | Erlaubte Runen-Sets, Mehrfachauswahl. Nur gleichgroße Sets pro Slot (2er oder 4er). |
| **Set 3** | Erscheint nur, wenn Set 1 und Set 2 beide 2er-Sets sind. |
| **Mainstats** | Erlaubte Mainstats für Slot 2, 4, 6. Mehrfachauswahl möglich, leer = beliebig. |
| **Artefakte** | Attribut- und Typ-Artefakt: Fokus (HP/ATK/DEF) und bis zu 2 Substats, leer = beliebig. |
| **Min-Stats** | Mindestwerte (z.B. Min SPD 200). Ein Klick auf den aktuellen Wert übernimmt ihn. Der Regler daneben bestimmt, wie wichtig der Stat ist. |
| **Runen-Priorität** | Links umschalten und Monster ziehen. Niedrigere Zahl = bekommt zuerst die besten Runen aus dem Pool. |
| **Zugreihenfolge** | Nummerierte Reihenfolge pro Team. Ziehe Monster oder nutze die Pfeile neben ihnen. Ein optionaler SPD-Tick neben dem Namen legt den Geschwindigkeitsbereich für den gewählten Modus fest. |

Den Optimierungsmodus wählst du im Builder neben **Optimieren**. Siehe [Optimierungsmodi](#optimierungsmodi).

### 6. Optimieren

Klicke auf **Optimieren**. Der Optimizer:
1. Beachtet alle Set-, Mainstat-, Min-Stat- und Turn-Order-Vorgaben
2. Weist passende Artefakte basierend auf Artefakt-Build-Vorgaben zu
3. Zeigt während der Berechnung einen Fortschrittsdialog

Das Ergebnis zeigt pro Monster:
- Zugewiesene Runen (Slot 1–6) mit allen Stats
- Zugewiesene Artefakte
- Berechnete Endwerte (HP, ATK, DEF, SPD, CR, CD, RES, ACC)
- Leader-Skill-Boni und bei vorhandener Ausgangsausrüstung einen Vorher-Nachher-Vergleich

### 7. Ergebnis speichern & vergleichen

Klicke auf **Speichern** im Ergebnis-Dialog. Unter dem jeweiligen **Gespeichert**-Unter-Tab kannst du frühere Optimierungen laden, ansehen und löschen.

---

## Build-Konfiguration

### Optimierungsmodi

| Profil | Beschreibung |
|---|---|
| `Smart (KI)` | KI-gestützte Suche – schnell und in den meisten Fällen die beste Wahl |
| `Maximum` | Exakte globale Optimierung über alle Monster gleichzeitig – langsamer, aber mathematisch optimal |

## Gemeinsame Runen- und Artefaktstatistiken

Bei laufendem SWEX übernimmt das SWTO-Plugin die Werte, wenn du im Spiel unter **Monster-Info → Statistiken** den Runen- oder Artefaktbereich auswählst. In SWTO kannst du das Teilen der aggregierten Runen- und Artefaktwerte einzeln aktivieren. Dein Account-Export bleibt lokal.

Die **Build-Einstellungen** laden für Monster ohne eigene Vorgaben automatisch verfügbare Community-Vorschläge und Spielstatistiken. Violette Chips und Auswahlfelder zeigen übernommene Vorschläge an.

SWTO berücksichtigt die Set-Häufigkeiten bei der Optimierung ohne vorgegebene Sets. Bestätigte Collab-Versionen und ihre Summoners-War-Gegenstücke können dieselbe Statistik nutzen. Weitere Details stehen in der [SWEX-Anleitung](apps/swex-plugin/README.md).

---

## Systemanforderungen

- **Betriebssystem:** Windows 10/11
- **Summoners War JSON-Export:** z.B. via SWEX

---

## Lizenz

Die App erfordert einen gültigen Lizenz-Key. Beim ersten Start wirst du zur Eingabe aufgefordert. Der Key wird online aktiviert und kann mit derselben Full-Lizenz auf Desktop und Mobile genutzt werden (mehrere Geräte pro Lizenz gemäß Serverkonfiguration). Lizenz und Key sind im **Einstellungen**-Tab einsehbar und verwaltbar.

### Cloud Learning (Full-Lizenz)

- Nur **Full-Lizenzen** nehmen am Cloud-Learning teil.
- Bei **Trial-Lizenzen** läuft das Optimierer-Lernen lokal. Der gemeinsame Katalog für Runenstatistiken ist eine eigene Funktion.
- Gespeichert werden nur abgeleitete Optimizer-Metriken und Build-Entscheidungen (Sets/Mainstats/Artefakte), keine kompletten Account-Dumps.
