// Texte der HA-Oberfläche (Design docs/designs/ha-oberflaeche.md, Pakete A5, A5b und A6).
// Ein ES-Modul ohne Abhängigkeiten. Die Texte stehen wörtlich im Design.
// Stellen ohne Design-Text sind mit „// neu, nicht im Design“ markiert.
//
// Platzhalter stehen in {geschweiften Klammern} und werden mit fuellen()
// eingesetzt. Fehlt ein Wert, nimmt fuellen() den Vorgabewert aus DEFAULT.
// Texte sind für Eltern gedacht: keine Fachbegriffe wie UID oder Revision.

// Vorgabewerte für Platzhalter (Beispiele aus dem Design).
export const VERWALTER = { akk: 'den Administrator', dat: 'dem Administrator' };

const DEFAULT = {
  box: 'Box 1',
  grenze: '2 GB',
  verwalter_akk: VERWALTER.akk,
  verwalter_dat: VERWALTER.dat,
  suchwort: 'Suchwort',
  angekommen: '2',
  anzahl: '3',
  tobie: 'Löwe',
  ziel: 'Abenteuer im Wald',
  vorher: 'Kommissar Kralle',
  tage: 'Mo, Di, Mi, Do, So',
  zeit: 'vor 2 Minuten',
  uhr: '21:01', // Abnahme A-1b: „Aufgelegt um {uhr}, …“
  serie: 'Lange Serie',
  nr: '1',
  gesamt: '2',
  tobies: '0 Tobies', // A7: Zählzeile der Suche
  sammlungen: '6 Sammlungen',
  folgen: '102 Folgen und Lieder',
  name: 'Lange Serie', // A9: „{name} wählen“, „Folgen von {name}“
  box_zwei: 'Box 2', // A9/A10: zweite Box im Satz „Leg den Tobie auf Box 1 oder Box 2“
  einheit: 'Folge', // A9: „Lange Serie · Folge“
  grund: 'Änderungen sind gerade gesperrt.', // A10: Grund auf der Karte „Konnte nicht zugeordnet werden“
  felder: 'Cover, Art', // Online-Suche: Feldnamen im Satz
  quelle: 'Apple', // Online-Suche: Name der Quelle
  andere: 'Tonies', // Online-Suche: die andere Quelle
  uhr_bis: '14:20', // Online-Suche: Ende einer Pause
  erledigt: '12',
  max: '500', // Online-Suche: Höchstzahl der Liste der Änderungen
  geaendert: '120',
  vorschlaege: '38',
  keiner: '12',
  titel: 'Titel', // Online-Suche: Titel eines Treffers
  stand: '12.11. 08:00',
  alter: '3', // Online-Suche: „ab 3“
  feld: 'Cover',
  folge: 'Der Anfang',
  text: 'Cover und Art von Apple',
};

// Ersetzt {name} durch werte.name, sonst durch den Vorgabewert. Unbekannte Platzhalter bleiben stehen.
export function fuellen(text, werte = {}) {
  return text.replace(/\{([a-z_]+)\}/g, (platzhalter, name) => {
    const wert = werte[name] ?? DEFAULT[name];
    return wert === undefined ? platzhalter : String(wert);
  });
}

// Rückfall für unbekannte Codes und für Standardtexte (Abschnitt 6.1).
export const FALLBACK = 'Das hat nicht geklappt. Versuche es noch einmal. Wenn es wieder nicht geht, sag {verwalter_dat} Bescheid.';

// Fehlertexte: Code aus dem Vertrag (Abschnitt 7) → Text mit der nächsten Handlung.
// Schlüssel ohne Vertragscode stehen am Ende (Seite selbst).
export const FEHLER = {
  // Vertrag, Abschnitt 6.1 (Alltagscodes)
  medien_nicht_erreichbar: 'Das NAS antwortet gerade nicht. Versuche es in ein paar Minuten noch einmal. Wenn es so bleibt, sag {verwalter_dat} Bescheid.',
  medien_schreibfehler: 'Das Speichern auf dem NAS hat nicht geklappt. Versuche es gleich noch einmal. Wenn es so bleibt, sag {verwalter_dat} Bescheid.',
  kein_speicher: 'Auf dem NAS ist kein Platz mehr. Bitte {verwalter_dat} Bescheid sagen.',
  mqtt_nicht_verbunden: 'Die Verbindung zu den Boxen ist gerade gestört. Es wurde nichts gesendet. Versuche es gleich noch einmal.',
  box_offline: '{box} ist aus oder nicht im WLAN. Schalte sie ein und versuche es noch einmal.',
  github_nicht_erreichbar: 'GitHub antwortet gerade nicht, darum weiß HA nicht, welche Version es gibt. Versuche es in ein paar Minuten noch einmal.', // Box-Update (U3)
  update_laeuft: 'Auf dieser Box läuft schon ein Update. Warte, bis es fertig ist.',
  keine_neuere_version: 'Es gibt keine neuere Version für diese Box. Eine Version, die schon einmal nicht geklappt hat, wird nicht noch einmal angeboten. Die Anzeige wird gleich neu geladen.', // Box-Update (U3)
  konfig_nicht_bereit: 'Änderungen sind gerade gesperrt. Bitte {verwalter_dat} Bescheid sagen.',
  unauthorized: 'Dafür fehlt dir die Berechtigung. Frag {verwalter_akk}.',
  zuordnung_geaendert: 'Jemand hat gerade etwas anderes geändert. Die Ansicht ist neu geladen. Bitte versuche es noch einmal.',
  stand_veraltet: 'Jemand hat gerade etwas anderes geändert. Die Ansicht ist neu geladen. Bitte versuche es noch einmal.',
  lernmodus_laeuft: 'Auf {box} läuft schon das Anlernen für ein anderes Hörspiel. Beende es zuerst.',
  format_nicht_erlaubt: 'Dieses Dateiformat spielt die Box nicht. Erlaubt sind MP3, M4A, M4B, AAC, FLAC, OGG, Opus und WAV.',
  datei_zu_gross: 'Die Datei ist zu groß (mehr als {grenze}). Kopiere sie am Computer in den Eingang-Ordner auf dem NAS. Frag {verwalter_akk} nach dem Ordner.',
  zu_viele_uploads: 'Es laufen schon mehrere Uploads. Die Seite wartet und sendet danach weiter.', // neu, nicht im Design (kein Fehler, nur Wartetext)
  name_ungueltig: 'Dieser Name geht nicht. Bitte kürzer oder anders schreiben.',
  einstellung_ungueltig: 'Eine Einstellung passt nicht. Nichts wurde geändert. Prüfe die Eingabe und versuche es noch einmal.', // neu, nicht im Design (Design verweist auf 4.6, dort steht kein Text)
  sortierung_laeuft: 'Es wird gerade einsortiert. Versuche es in einer Minute noch einmal.',
  upload_laeuft: 'Es läuft schon ein Hochladen. Warte, bis es fertig ist.',
  kein_lernmodus: 'Es läuft gerade kein Anlernen. Starte es noch einmal.',
  serie_nicht_gefunden: 'Das gibt es nicht mehr. Die Ansicht ist neu geladen.',
  folge_nicht_gefunden: 'Das gibt es nicht mehr. Die Ansicht ist neu geladen.',
  eintrag_nicht_gefunden: 'Das gibt es nicht mehr. Die Ansicht ist neu geladen.',
  kennung_ungueltig: 'Dieser Tobie ist hier nicht bekannt. Lege ihn auf eine Box.',
  ziel_ungueltig: 'Das geht als Ziel nicht. Wähle etwas anderes.',
  zu_viele_aenderungen: 'Das waren gerade sehr viele Änderungen. Warte eine Minute und versuche es noch einmal.',
  cover_ungueltig: 'Das Bild geht nicht. Nimm ein anderes Foto.',
  wunsch_ungueltig: 'Das passt so nicht zusammen. Wähle noch einmal, was du hochlädst.',
  neu_einsortieren_nicht_moeglich: 'Das lässt sich nicht mehr anders einsortieren, weil schon etwas daran geändert wurde. Lege es in den Papierkorb und lade es noch einmal hoch.',
  hoerkopie_warteschlange_voll: 'Gerade sind viele Hörproben in Arbeit. Versuche es in einer Viertelstunde noch einmal. Auf der Box spielt es schon.',
  zu_viele_streams: 'Es läuft schon auf mehreren Geräten etwas. Beende dort das Hören und versuche es noch einmal.',
  rueckfrage_abgelaufen: 'Das hat zu lange gedauert. Der Tobie spielt wie vorher.',
  wer_ungueltig: 'Diese Auswahl gibt es nicht mehr. Die Ansicht ist neu geladen.', // Stufe B (Befehle 50, 51, 53, 54)
  zu_viele_favoriten: 'Es gibt schon sehr viele Favoriten. Nimm zuerst einen heraus.', // Stufe B (Befehl 55)
  nichts_wartet: 'Die Box wartet auf nichts mehr. Die Ansicht ist neu geladen.', // Auswahl je Box (Befehl 68)
  // Online-Suche (Vertrag W, Abschnitt 7, seit 18.11.)
  treffer_abgelaufen: 'Die Suche ist zu alt. Such bitte noch einmal.',
  vorschlag_nicht_gefunden: 'Diesen Vorschlag gibt es nicht mehr. Die Ansicht ist neu geladen.',
  aenderung_nicht_gefunden: 'Diese Änderung gibt es nicht mehr. Die Ansicht ist neu geladen.',
  lauf_nicht_gefunden: 'Diesen Lauf gibt es nicht mehr. Die Ansicht ist neu geladen.',
  lauf_laeuft_schon: 'Es läuft schon eine Suche über die Bibliothek.',
  online_nicht_erreichbar: 'Online-Suche gerade nicht erreichbar, später noch einmal.',

  // Vertrag, Abschnitt 7, ohne Design-Text
  invalid_format: 'Die Eingabe passt nicht. Versuche es noch einmal. Wenn es wieder nicht geht, sag {verwalter_dat} Bescheid.', // neu, nicht im Design
  unknown_command: 'Die Seite ist veraltet. Bitte lade sie neu (am Handy: Seite nach unten ziehen oder Browser neu öffnen).',
  unknown_error: FALLBACK,
  zuordnung_existiert: 'Dieser Tobie liegt schon woanders. Wenn du ihn umlegen willst, bestätige das noch einmal.', // neu, nicht im Design
  tobies_betroffen: 'Es hängen noch Tobies daran. Willst du trotzdem weitermachen? Dann bestätige das.', // neu, nicht im Design (kein Fehler, die Seite fragt nach)
  hoerkopie_wartet: 'Die Hörprobe wird noch vorbereitet. Versuche es in einer Minute noch einmal. Auf der Box spielt es schon.', // neu, nicht im Design
  cover_nicht_gefunden: 'Dieser Eintrag hat noch kein Bild.', // neu, nicht im Design
  warteschlange_voll: 'Es warten schon 5 Tobies. Warte, bis einer aufgelegt ist, oder nimm einen aus der Liste.', // Vertrag W, Änderung 13.11. (A0-Q)
  warteschlange_doppelt: 'Das wartet schon.', // Vertrag W, Änderung 13.11. (A0-Q)

  // Standardtext (Design 6.1: nur Administratoren sehen den Code dahinter)
  anfrage_id_konflikt: FALLBACK,
  export_nicht_gefunden: FALLBACK,
  export_ungueltig: FALLBACK,
  box_unbekannt: FALLBACK,
  konfig_zu_gross: FALLBACK,
  reihenfolge_ungueltig: FALLBACK,
  datei_existiert: FALLBACK,
  serie_existiert: FALLBACK,

  // Seiten-eigene Texte aus Abschnitt 6.1 (kein Vertragscode)
  verbindung_abgebrochen: 'Die Verbindung ist abgebrochen. Ob die Datei angekommen ist, siehst du in ein paar Minuten unter „Zuletzt hinzugefügt“. Wenn nicht, wähle sie noch einmal.',
  abspiel_link_abgelaufen: 'Die Verbindung ist abgebrochen. Tippe auf Abspielen, dann geht es weiter.',
  browser_spielt_nicht: 'Das kann dieser Browser nicht abspielen. Auf der Box spielt es trotzdem.',
};

// Hörproben (Design 6.1, Zustände ohne Fehlercode).
export const HOERPROBE = {
  vorbereitung: 'Die Hörprobe wird vorbereitet. Bei einem Lied dauert das etwa eine Minute, bei einem langen Hörbuch bis zu einer halben Stunde. Du kannst die Seite offen lassen, sie sagt Bescheid. Auf der Box spielt es schon.',
  fertig: 'Die Hörprobe ist fertig.',
  keine_datei: 'Für diese Datei gibt es keine Hörprobe. Auf der Box spielt sie trotzdem.',
};

// Gründe „bitte kurz ansehen“ (Design 7.3, Punkt 6, plus art_geraten und serie_name_doppelt aus 6.1 und 7.3).
export const GRUENDE = {
  tags_fehlen: 'In der Datei steht kein Albumname. Name und Hörspiel sind aus dem Dateinamen geraten.',
  serie_aus_interpret: 'Das Hörspiel ist aus dem Künstlernamen in der Datei abgeleitet.',
  serie_aus_ordner: 'Das Hörspiel ist aus dem Ordnernamen abgeleitet.',
  serie_widerspruch: 'Die Dateien nennen verschiedene Hörspiele. Das häufigste wurde genommen.',
  serie_mehrdeutig: 'Es passten mehrere Hörspiele. Das älteste wurde genommen.',
  nummer_widerspruch: 'Die Dateien nennen verschiedene Folgen-Nummern.',
  nummer_doppelt: 'Diese Folgen-Nummer gibt es in dem Hörspiel schon.',
  track_doppelt: 'Die Reihenfolge der Kapitel ist nicht eindeutig.',
  track_teils_leer: 'Die Reihenfolge der Kapitel ist nicht eindeutig.',
  name_geaendert: 'Der Name ging so nicht und wurde angepasst.',
  folge_gleicher_name: 'Eine Folge mit diesem Namen gibt es schon.',
  teilweise_doppelt: 'Ein Teil war schon da und wurde nicht noch einmal abgelegt.',
  vorgabe_serie_fehlt: 'Das gewählte Hörspiel gibt es nicht mehr.',
  serie_name_doppelt: 'Einen Eintrag mit diesem Namen gab es schon. Der neue heißt „Kapitän Knopf (2)“.',
  art_geraten: 'Die Art ist geraten. Stimmt das?',
};

// Hinweise und Gründe „geht nicht“ (Design 7.3, Punkt 6, zweiter Absatz, und 6.1; Hinweise aus dem Vertrag ohne Design-Text).
export const HINWEISE = {
  kopierschutz: 'Diese Datei ist kopiergeschützt (zum Beispiel von Audible oder Apple Books). Die Box kann sie nicht abspielen. Nimm eine Datei ohne Kopierschutz.',
  nicht_lesbar: 'Die Datei ist kaputt oder unvollständig. Bitte noch einmal kopieren.',
  probedekodierung_fehlgeschlagen: 'Die Datei ist kaputt oder unvollständig. Bitte noch einmal kopieren.',
  keine_audiodateien: 'Darin ist keine Audiodatei.',
  ffprobe_fehlt: 'Das Prüfprogramm fehlt. Bitte {verwalter_dat} Bescheid sagen.',
  verschieben_fehlgeschlagen: 'Das Ablegen hat nicht geklappt. Versuche es später noch einmal, sonst frag {verwalter_akk}.',
  doppelt: 'Das gab es schon und wurde nicht noch einmal angelegt.',
  gruppe_unvollstaendig: 'Es fehlt noch eine Datei. {angekommen} von {anzahl} Dateien sind angekommen. Wähle die fehlende Datei noch einmal. Kommt sie nicht, wird mit den vorhandenen einsortiert und mit „Bitte ansehen“ markiert.',
  datei_fehlt: 'Eine Datei aus dieser Folge fehlt auf dem NAS. Sie wird beim nächsten Prüfen aus der Liste genommen.', // neu, nicht im Design
  pruefung_nicht_moeglich: 'Die Datei lässt sich gerade nicht prüfen. Bitte {verwalter_dat} Bescheid sagen.', // neu, nicht im Design
  doppelte_id_korrigiert: 'Ein Eintrag war doppelt vorhanden. Die jüngere Kopie wurde neu benannt.', // neu, nicht im Design
  serie_json_ungueltig_repariert: 'Die Angaben einer Serie waren beschädigt und sind repariert. Bitte kurz prüfen, ob alles stimmt.', // neu, nicht im Design
  reservierter_ordner: 'Ein Ordner mit einem reservierten Namen liegt im Medien-Ordner. Er wird nicht einsortiert.', // neu, nicht im Design
};

// Eingang: Band in der Bibliothek, Punkt am Reiter, „Daraus ist geworden“ (Design 5.2 Punkt 2a, 6, 7.3 Punkt 3b und 10; Paket A11b).
// Die Gründe selbst stehen in GRUENDE und HINWEISE; hier nur, was um sie herum steht. Platzhalter: anzahl, name, art, einheit, text.
export const EINGANG = {
  band: {
    laeuft: { eins: '1 Eintrag wird gerade hinzugefügt.', mehr: '{anzahl} Einträge werden gerade hinzugefügt.' }, // Design 5.2
    pruefen: { eins: '1 neuer Eintrag bitte kurz ansehen.', mehr: '{anzahl} neue Einträge bitte kurz ansehen.' }, // Design 5.2 (orange)
    fehler: { eins: '1 Eintrag geht nicht.', mehr: '{anzahl} Einträge gehen nicht.' }, // neu, nicht im Design (rote Karte „Geht leider nicht.“, 7.3 3c)
    fertig: 'Alles hinzugefügt.', // Design 5.2
  },
  punkt: 'Es wird gerade etwas hinzugefügt.', // neu, nicht im Design (nur für Screenreader am Punkt des Reiters „Bibliothek“)
  grund_sonst: 'Beim Einsortieren war etwas unsicher. Schau kurz, ob Name und Art stimmen.', // neu, nicht im Design (Rückfall für unbekannte Codes)
  gruppe_ohne_zahl: 'Es fehlt noch eine Datei. Wähle die fehlende Datei noch einmal. Kommt sie nicht, wird mit den vorhandenen einsortiert und mit „Bitte ansehen“ markiert.', // neu: Satz aus 6.1 ohne Zahlen (der Eingang nennt sie nicht)
  daraus: 'Daraus ist geworden: {text}', // Design 7.3 Punkt 3b
  daraus_neu: '{art} „{name}“ · {einheit}', // Design 7.3 3a: „Hörbuch „Kapitän Knopf“ · 3 Kapitel“
  daraus_neu_ohne_zahl: '{art} „{name}“', // AM26: Hörbuch aus einer Datei, Kapitelzahl unbekannt
  daraus_neu_ohne_art: 'Neuer Eintrag „{name}“ · {einheit}', // neu, nicht im Design (Art unbekannt)
  daraus_dazu: '„{name}“ · {einheit}', // Design 7.3 3a: „„Lange Serie“ · Folge 13–15“ (ohne Nummern: „3 neue Folgen“)
  daraus_einzeln: '„{name}“ · {einheit}', // Design 7.3 3a: „„Der Mond und der Fuchs“ · einzelnes Lied“
  daraus_weitere: 'und {anzahl} weitere', // neu, nicht im Design
  daraus_nichts: 'Nichts davon ist neu einsortiert worden.', // neu, nicht im Design (Eintrag ohne Ergebnis)
  art: { hoerspiel: 'Hörspiel', hoerbuch: 'Hörbuch', musik: 'Album', geschichte: 'Geschichten' }, // Design 7.3 Tabelle a)
  einheit: { // Zahl und Wort für die neu angelegten Folgen
    hoerspiel: { eins: '1 Folge', mehr: '{anzahl} Folgen' },
    hoerbuch: { eins: '1 Kapitel', mehr: '{anzahl} Kapitel' },
    musik: { eins: '1 Lied', mehr: '{anzahl} Lieder' },
    geschichte: { eins: '1 Geschichte', mehr: '{anzahl} Geschichten' },
  },
  einheit_dazu: { // Zahl und Wort für Folgen, die zu einem vorhandenen Eintrag kamen
    hoerspiel: { eins: '1 neue Folge', mehr: '{anzahl} neue Folgen' },
    hoerbuch: { eins: '1 neuer Teil', mehr: '{anzahl} neue Teile' },
    musik: { eins: '1 neues Lied', mehr: '{anzahl} neue Lieder' },
    geschichte: { eins: '1 neue Geschichte', mehr: '{anzahl} neue Geschichten' },
  },
  einzeln: { musik: 'einzelnes Lied', hoerspiel: 'einzelne Folge', hoerbuch: 'einzelnes Hörbuch', geschichte: 'einzelne Geschichte' },
};

// Sätze der Status-Karte einer Box (Design 5.1.1). Platzhalter: anzeige, serie, folge, zeit, prozent.
export const STATUS = {
  spielt: '{anzeige} spielt „{serie}“ · {folge}.',
  spielt_ohne_serie: '{anzeige} spielt etwas.', // neu, nicht im Design
  pausiert: '{anzeige} ist pausiert bei „{serie}“.',
  pausiert_ohne_serie: '{anzeige} ist pausiert.', // Ü3-B12: ohne Serie kein leeres „“
  bereit: '{anzeige} ist bereit. Es liegt kein Tobie auf.',
  herunterfahren: '{anzeige} geht gerade aus.',
  offline: '{anzeige} ist aus oder nicht im WLAN.',
  nie_gemeldet: '{anzeige} hat sich noch nicht gemeldet.',
  folge_mit_nummer: 'Folge {nummer}: {folge}',
  folge_ohne_nummer: '{folge}', // neu, nicht im Design
  akku: 'Akku {prozent} %.',
  akku_laedt: 'Akku {prozent} %, lädt.',
  akku_am_strom: 'Akku {prozent} %, am Strom.', // Ladeschutz, 02.12.: Strom am Eingang, die Box meldet aber nicht „lädt“
  akku_fast_leer: 'Akku fast leer ({prozent} %). Bitte laden.',
  zuletzt: 'Zuletzt gesehen: {zeit}. Akku war bei {prozent} %.',
  zuletzt_ohne_akku: 'Zuletzt gesehen: {zeit}.', // neu, nicht im Design
  konfig_wartet: 'Neue Zuordnungen kommen auf die Box, sobald sie wieder im WLAN ist.',
  // `status.still` (Ohne Überraschung, 04.12.): ersetzt den Satz zur Wiedergabe; Akku- und Offline-Hinweise bleiben
  still_ohne_zuordnung: '{anzeige}: Ein Tobie liegt auf, die Box kennt ihn noch nicht.',
  still_gesperrt: '{anzeige}: Ein Tobie liegt auf, den die Box nicht lesen kann.',
  still_fehlt: '{anzeige}: „{serie}“ ist noch nicht auf der Box.',
  still_fehlt_ohne_serie: '{anzeige}: Ein Hörspiel ist noch nicht auf der Box.', // Name nicht in der eigenen Bibliothek
  // Lücke ohne Netz (Design 6, Zeilen 3 bis 8): stilles Warten auf den Rest einer Folge; `figur_liegt` entscheidet über den Satz bei „bereit“
  still_luecke: '{anzeige}: „{serie}“ wartet auf den Rest. Der Tobie kann liegen bleiben.',
  still_luecke_ohne_serie: '{anzeige}: Ein Hörspiel wartet auf den Rest. Der Tobie kann liegen bleiben.',
  luecke_nicht_im_wlan: 'Die Box ist gerade nicht im WLAN.',
  beendet_liegt: '{anzeige}: Die Folge ist zu Ende. Der Tobie liegt noch auf.',
  bereit_liegt: '{anzeige} ist bereit. Ein Tobie liegt auf.',
  bereit_ohne_angabe: '{anzeige} ist bereit.', // ältere Box ohne `figur_liegt`
};

// Leere Zustände (Design 6.2): Bildbeschreibung, Satz, Knopf.
export const LEER = {
  bibliothek: { bild: 'leeres Regal mit Lücke und Note', satz: 'Noch nichts da.', knopf: 'Hinzufügen' },
  filter: { bild: 'Lupe mit Fragezeichen', satz: 'Nichts gefunden.', knopf: 'Filter zurücksetzen' },
  start: { bild: 'leeres Regal mit Lücke und Note', satz: 'Noch nichts da.', knopf: 'Zur Bibliothek' }, // Design 5.1 Punkt 5
  tobies: { bild: 'lächelnder Tobie über der Box', satz: 'Noch keine Tobies. Leg einen auf eine Box.', knopf: 'Zu den Geräten' }, // Design 6.2
  keine_box: { bild: 'schlafende Box mit Zzz und gezogenem Stecker', satz: 'Noch keine Box eingerichtet. Bitte {verwalter_dat} Bescheid sagen.', knopf: 'Jetzt neu laden' },
  auswahl_leer: { bild: 'Lupe mit Fragezeichen', satz: 'Keine Einträge in der Auswahl', knopf: 'Filter zurücksetzen' }, // Filter „Auf den Boxen“ ohne Treffer (Ohne Überraschung, 04.12.)
  suche: { bild: 'Lupe mit Fragezeichen', satz: 'Nichts gefunden zu „{suchwort}“.', knopf: 'Suche löschen' },
  papierkorb: { bild: 'Papierkorb mit Haken', satz: 'Der Papierkorb ist leer.', knopf: 'Zur Bibliothek' },
  gehoert: { bild: 'Kopfhörer mit leerem Diagramm', satz: 'Noch nichts gehört.', knopf: 'Zur Bibliothek' }, // B4-OFFEN: Design 5.10 nennt hier noch einen zweiten Satz (wann etwas erscheint); die Prüfung AM16/AM17 (texte.test.mjs) verbietet ihn
};

// Seite „Geräte“ (Design 3.4, ersetzt „Mehr“, Runde 15). Boxen, Karten für neue Tobies, Abends, Zeile „Gehört“.
export const GERAETE = {
  titel: 'Geräte',
  abends: { titel: 'Abends', erklaerung: 'Gute Nacht und Leise-Zeiten' },
  gehoert: { titel: 'Wer hat was gehört?', erklaerung: 'Rangliste, Hörzeit pro Tag, Tageszeiten' }, // Titel Design 3.4; Erklärung nur im Prototyp (Stufe B)
  neuer_tobie: {
    titel: 'Neuer Tobie auf {box} – was soll er spielen?', zeile: 'Gerade aufgelegt, {zeit}.', zeile_ohne: 'Gerade aufgelegt.', // Design 7.1 (ohne Zeit, wenn die Uhr der Box nicht stimmt)
    zeile_uhr: 'Aufgelegt um {uhr}, {zeit}.', // Abnahme A-1b (Tobias, 13.11.): bei mehreren unbekannten Tobies die Uhrzeit, damit man sie unterscheidet
  },
  neue_tobies: { titel: '{anzahl} neue Tobies auf {box}' }, // Design 5.13 (N12)
  wartet: { titel: 'Wartet auf einen neuen Tobie', zeile1: 'Nächster neuer Tobie auf {box}', zeile2: 'spielt „{serie}“ · Nr. {nr} von {gesamt}', abbrechen: 'Nicht mehr warten' }, // Design 5.13
  platz_bekommen: { titel: 'Ein neuer Tobie hat einen Platz bekommen.', frage: 'Name geben?', name_geben: 'Name geben', spaeter: 'Später' }, // Design 5.13 (N11)
  nicht_zugeordnet: { titel: 'Konnte nicht zugeordnet werden', jetzt_zuordnen: 'Jetzt zuordnen' }, // Design 5.13 (N20); der Grund kommt vom Backend oder aus FEHLER
  grund_gesperrt: 'Änderungen sind gerade gesperrt.', // Design 5.13, Tabelle „Liste gesperrt“
  grund_sonst: 'Es hat gerade nicht geklappt. Tippe auf „Jetzt zuordnen“.', // neu, nicht im Design (Grund, wenn die Liste nicht gesperrt ist)
  versehen: 'Das war ein Versehen', // Design 7.1 (Kurzform auf der Karte; auf der Seite „Das war ein Versehen, nicht merken“)
  neue_zeile: 'Tobie zuordnen', // neu, nicht im Design (Name der Zeilen bei mehreren neuen Tobies, für Screenreader)
  wartet_ziel_weg: 'ein Eintrag, den es nicht mehr gibt', // neu, nicht im Design (Ziel der Vormerkung wurde gelöscht)
  wartet_blatt: { schliessen: 'Zurück' }, // neu, nicht im Design
};

// Vergangene Zeit für „Gerade aufgelegt, vor 2 Minuten.“ (Design 7.1)
export const VOR = {
  jetzt: 'vor weniger als einer Minute',
  minuten: { eins: 'vor {anzahl} Minute', mehr: 'vor {anzahl} Minuten' },
  stunden: { eins: 'vor {anzahl} Stunde', mehr: 'vor {anzahl} Stunden' },
  tage: { eins: 'vor {anzahl} Tag', mehr: 'vor {anzahl} Tagen' },
};

// Tobies zuordnen, Meldungen und Namen (Design 5.4, 5.7, 5.13, 6.3, 7.1; Runde 17: R17-3, R17-5, R17-6, N27).
export const TOBIE = {
  ohne_name: 'Tobie ohne Namen', // Design 5.4, Ergänzung b
  zugeordnet_neu: 'Fertig: {tobie} spielt jetzt „{ziel}“.', // Design 5.4, neuer Tobie
  zurueckgestellt: '{tobie} spielt wieder „{ziel}“.', // neu, nicht im Design („Zurückstellen“ auf der Seite des Tobies)
  zugeordnet_umgehaengt: '{tobie} spielt jetzt „{ziel}“ (vorher „{vorher}“).', // Design 5.4, R17-3
  rueckgaengig: 'Rückgängig',
  rueckgaengig_gemacht: 'Rückgängig gemacht.', // neu, nicht im Design (Ansage für Screenreader, wie im Prototyp)
  vorher: 'Vorher: {vorher}', // Design 5.4: „Vorher: Kommissar Kralle · Zurückstellen“; der Punkt und „Zurückstellen“ sind ein eigener Knopf
  zurueckstellen: 'Zurückstellen',
  neuer_tobie_meldung: 'Neuer Tobie auf {box}.', // Design 5.13 (R17-6): „Neuer Tobie auf Box 1“; „Zuordnen“ ist der Knopf daneben
  zuordnen: 'Zuordnen',
  aufgelegt_zugeordnet: '{box}: Der neue Tobie spielt jetzt „{ziel}“.', // Design 5.13, Auflegen
  name_geben: 'Name geben',
  name_frage: 'Wie soll er heißen?', // Design 7.1 (Weg 1) und 5.13 (Weg 2, R17-5)
  name_platzhalter: 'Name, zum Beispiel Farbe oder Tier', // Design 7.1
  plus_tobie: '+ Tobie', // Design 5.3 (N27)
  weiteren_tobie: 'Weiteren Tobie geben', // Design 5.3 (aria-label, X20f)
  einem_tobie_geben: 'Einem Tobie geben …', // Design 5.3
  noch_kein_tobie: 'Noch kein Tobie', // Design 5.3
  neue_tobies_punkt: '1 neuer Tobie', // Design 3.1, für Screenreader am Reiter „Geräte“
  neue_tobies_punkt_mehr: '{anzahl} neue Tobies', // neu, nicht im Design (Mehrzahl zu 3.1)
};

// Reiter „Tobies“, Tobie-Seite, Neuer Tobie, Zielwahl, Warteschlange (Design 5.4, 5.7, 5.13, 7.1, 7.2; Pakete A9 und A10).
// Stellen ohne Design-Text sind mit „neu, nicht im Design“ markiert.
export const TOBIES = {
  regal_label: 'Tobies', // neu, nicht im Design (aria-label des Regals)
  neuer: '+ Neuer Tobie', // Design 5.7
  suche: {
    label: 'Tobie suchen', // neu, nicht im Design (Beschriftung für Screenreader)
    platzhalter: 'Tobie suchen (Name oder was er spielt)', // Design 5.7
    keiner: 'Kein Tobie gefunden zu „{suchwort}“.', // Design 5.7
    loeschen: 'Suche löschen', // Design 5.7
  },
  kachel_aria: '{tobie}, spielt {ziel}', // Design 5.7
  box_egal: 'irgendeiner Box', // Design 5.13 („irgendeine Box“)
  wartet: {
    titel: 'Nächster neuer Tobie auf {box} spielt „{ziel}“', // Design 5.7
    zeile: 'Wartet auf einen unbekannten Tobie', // Design 5.7
    abbrechen: 'Abbrechen', // Design 5.7
    abgebrochen: 'Vormerkung abgebrochen.', // Design 5.13
  },
  seite: {
    frage: 'Was soll {tobie} spielen?', // Design 5.7
    dieser: 'dieser Tobie', // Design 5.7 („Was soll dieser Tobie spielen?“ ohne Namen)
    spielt_jetzt: 'Spielt jetzt', // Design 5.4
    weg: { satz: 'Diesen Tobie gibt es nicht mehr.', link: 'Zu den Tobies' }, // neu, nicht im Design
  },
  art: { // Design 5.4, Karte „Spielt jetzt“
    serie: { hoerspiel: 'Ganzes Hörspiel', hoerbuch: 'Ganzes Hörbuch', musik: 'Ganzes Album', geschichte: 'Ganze Geschichten' },
    serie_ohne: 'Ganze Serie', // neu, nicht im Design (solange die Art nicht bekannt ist)
    folge: '{serie} · {einheit}', // Design 5.4 („Lange Serie · Folge“)
    einzeltitel: 'Einzeltitel', // Design 5.4
    aktion: 'Aktion', // Design 5.4
    weg: 'gibt es nicht mehr', // neu, nicht im Design (Ziel wurde gelöscht)
  },
  name: {
    titel: 'Namen ändern', // Design 5.7
    label: 'Name', // neu, nicht im Design
    speichern: 'Name speichern', // Design 5.7
    gespeichert: 'Name gespeichert.', // Design 5.7
    leer: 'Bitte einen Namen eingeben.', // Design 6.3
  },
  vergessen: {
    knopf: 'Diesen Tobie vergessen …', // Design 5.7
    titel: 'Diesen Tobie vergessen?', // neu, nicht im Design
    satz: '„{tobie}“ spielt dann nichts mehr. Legst du ihn wieder auf eine Box, erscheint er unter „Geräte“ als neuer Tobie.', // neu, nicht im Design
    ja: 'Vergessen', // neu, nicht im Design
    nein: 'Abbrechen', // neu, nicht im Design
    fertig: 'Tobie vergessen.', // neu, nicht im Design
  },
  wahl: { // Zielwahl (Design 5.4)
    frage: 'Was soll er spielen?', // Design 7.1
    gruppe: 'Was soll er spielen?', // Design 5.4 (Name der Auswahl)
    serie: 'Ganze Serie', // Design 5.4
    folge: 'Folge oder Lied', // Design 5.4
    suchen_label: 'In der Bibliothek suchen', // Design 5.4
    arten: { alle: 'Alle', hoerspiel: 'Hörspiele', hoerbuch: 'Hörbücher', musik: 'Musik', geschichte: 'Geschichten' }, // Design 5.4
    art_label: 'Art', // neu, nicht im Design
    neu_reihe: 'Neu hinzugefügt', // Design 5.4 (N14)
    einzeltitel: 'Einzeltitel', // Design 5.4
    nichts: 'Nichts gefunden zu „{suchwort}“.', // Design 6.2
    suche_loeschen: 'Suche löschen', // Design 6.2
    leer: 'In der Bibliothek ist noch nichts da.', // neu, nicht im Design
    mehr: 'Mehr zeigen', // Design 5.4
    gute_nacht: 'Gute-Nacht-Karte', // Design 5.4
    gute_nacht_zeile: 'Timer, dann wird es still', // Design 5.4
    waehlen: '{name} wählen', // neu, nicht im Design (aria-label)
    folgen_von: 'Folgen von {name}', // neu, nicht im Design
    laedt: 'Wird geladen …', // neu, nicht im Design
  },
  neu: {
    weg1: { titel: 'Leg ihn jetzt auf eine Box', zeile: 'Die Seite wartet auf ihn' }, // Design 7.1
    weg2: { titel: 'Später auflegen', zeile: 'Erst wählen, was er spielen soll' }, // Design 7.1
    er_soll: 'Er soll spielen', // Design 7.1
    er_spielt: 'Er spielt', // Design 7.1
    fertig: 'Fertig', // Design 7.1 (fester Ziel, Weg 1)
    vormerken: 'Vormerken', // Design 5.13 (fester Ziel, Weg 2)
    ohne_box: 'Es ist noch keine Box eingerichtet. Bitte {verwalter_dat} Bescheid sagen.', // neu, nicht im Design
  },
  warten: {
    eine: 'Leg den Tobie auf {box}', // Design 7.1 (eine Box)
    zwei: 'Leg den Tobie auf {box} oder {box_zwei}', // Design 7.1
    viele: 'Leg den Tobie auf eine der Boxen', // neu, nicht im Design (mehr als zwei Boxen)
    satz: 'Ich warte auf einen Tobie, den ich noch nicht kenne.', // Design 7.1
    abbrechen: 'Abbrechen', // Design 7.1
  },
  erkannt: {
    titel: 'Neuer Tobie erkannt', // Design 7.1
    auf: 'auf {box}.', // Design 7.1
    versehen: 'Das war ein Versehen, nicht merken', // Design 7.1 (N13)
    frage_titel: 'Nicht merken?', // Design 7.1
    frage_satz: 'Der Tobie bleibt unbekannt. Legst du ihn wieder auf eine Box, erscheint er noch einmal.', // neu, nicht im Design
    frage_ja: 'Nicht merken', // neu, nicht im Design
    frage_nein: 'Abbrechen', // neu, nicht im Design
    verworfen: 'Nicht gemerkt.', // neu, nicht im Design
    woanders: 'Dieser Tobie wurde gerade woanders zugeordnet.', // Design 7.1 („Fehler“)
    weg: 'Dieser neue Tobie ist nicht mehr in der Liste. Vielleicht hat ihn jemand schon zugeordnet.', // neu, nicht im Design
    zu_den_tobies: 'Zu den Tobies', // neu, nicht im Design
  },
  queue: {
    box_frage: 'Auf welcher Box?', // Design 5.13
    box_label: 'Box', // neu, nicht im Design (Name der Auswahl)
    egal: 'Egal welche', // Design 5.13
    warte_titel: 'Nächster neuer Tobie auf {box} spielt „{ziel}“', // Design 5.13
    abbrechen: 'Abbrechen', // Design 5.13
    fertig: 'Fertig', // Design 5.13
  },
  geben: {
    ziel: 'Das soll er spielen', // neu, nicht im Design (Kopfzeile über dem Ziel)
    ziel_weg: 'Das gibt es nicht mehr.', // neu, nicht im Design
    spielt: 'spielt {ziel}', // neu, nicht im Design
    nichts: 'Noch nichts', // neu, nicht im Design
  },
  gespielt: {
    von: 'Gespielt von:', // Design 5.3
    von_leer: 'Gespielt von', // Design 5.3 (Beschriftung ohne Tobie)
    tobies: 'Tobies, die das spielen', // neu, nicht im Design (Name der Chips)
  },
  menue: { geben: 'Einem Tobie geben …' }, // Design 5.3 („⋯“ der Folge)
  gute_nacht: { anlegen_zu_tobies: 'Zu den Tobies' }, // neu, nicht im Design (Knopf im Blatt „So legst du einen Gute-Nacht-Tobie an“)
};

// Satz im Blatt „Leise-Zeit ändern“ (Design 5.8, N24).
export const LEISE = {
};

// Hochladen: echte Zustände während des Uploads (Design 5.6a, 7.3; R17-4).
export const UPLOAD = {
  bildschirm_anlassen: 'Bildschirm anlassen, bis es fertig ist.',
};

// Hinzufügen (Design 5.6, 5.6a, 7.3; Paket A11a): Seite, Blatt „Was lädst du hoch?“, Vorschau, Fortschritt und Ergebnis des eigenen Hochladens.
// Texte ohne Design-Text sind mit „neu, nicht im Design“ markiert, Texte aus dem Prototyp mit „Prototyp“.
export const HINZU = {
  dateien_waehlen: 'Dateien wählen', // Design 5.6
  ordner_waehlen: 'Ordner vom Computer wählen', // Design 5.6
  ziehen: 'Dateien oder Ordner hierher ziehen', // Design 5.6
  ziehen_los: 'Loslassen, dann geht es weiter.', // neu, nicht im Design (Fläche, während etwas darüber gezogen wird)
  zuletzt: 'Zuletzt hinzugefügt', // Design 5.6
  dateien: { eins: '1 Datei', mehr: '{anzahl} Dateien' }, // Design 7.3 („3 Dateien → …“)
  blatt: {
    titel: 'Was lädst du hoch?', // Design 5.6
    gewaehlt_eins: '1 Datei gewählt ({name}). Was ist das?', // Design 5.6 (bei einer Datei ohne „…“)
    gewaehlt_mehr: '{anzahl} Dateien gewählt ({name} …). Was ist das?', // Design 5.6
    vorschau_titel: 'Das passiert gleich', // Prototyp
    wohin_titel: 'Wohin soll es?', // Design 5.6 (G26c)
    wohin_suchen: 'Hörspiel, Buch oder Album suchen', // neu, nicht im Design (Beschriftung des Suchfelds)
    wohin_waehlen: 'Hörspiel, Buch oder Album wählen …', // Prototyp
    abbrechen: 'Abbrechen', // Design 5.6 (oben rechts im Blatt)
    aendern: 'Ändern', // Design 7.3
    zurueck: 'Zurück', // neu, nicht im Design (aus der Wahl „Wohin soll es?“ zu den Kacheln)
    hochladen: 'Hochladen', // Design 7.3
    welche_art: 'Welche Art?', // Design 5.6 (G26b)
    name: 'Name', // Prototyp
    name_von: 'Name von Datei {nr}', // Prototyp
    uebrige: 'Die übrigen {anzahl} Dateien heißen wie in ihren Angaben.', // Design 5.6 (G26d)
    was_wird: 'Was aus den Dateien wird', // Prototyp (Name der Liste „Kapitel 1 · Der Hafen“)
    weitere: '… und {anzahl} weitere', // Design 7.3
    zu_viele: 'Das sind zu viele Dateien auf einmal. Wähle höchstens {max} Dateien.', // neu, nicht im Design (`gruppe_anzahl` höchstens 200)
    nicht_hochgeladen: '„{datei}“ wird nicht hochgeladen.', // neu, nicht im Design (Überschrift der Warnung vor dem Hochladen)
    kein_name: 'Bitte einen Namen eingeben.', // Design 7.3
    kein_ziel: 'Bitte zuerst wählen, wohin es soll.', // Design 7.3
  },
  art_neu: { hoerspiel: 'Hörspiel', hoerbuch: 'Hörbuch', musik: 'Album', geschichte: 'Geschichten' }, // Design 7.3 Karte a)
  art_einzeln: { musik: 'Lied', geschichte: 'Geschichte', hoerspiel: 'Folge', hoerbuch: 'Hörbuch' }, // Design 7.3 Karte c)
  // Sätze der Vorschau (Design 7.3): Platzhalter dateien, name, nummern, anzahl, wort
  satz: {
    neu: {
      hoerspiel: 'neues Hörspiel „{name}“, {nummern}', hoerbuch: 'neues Hörbuch „{name}“, {nummern}', musik: 'neues Album „{name}“, {nummern}', geschichte: 'neue Geschichten „{name}“, {nummern}',
      hoerbuch_eins: 'neues Hörbuch „{name}“' // AM26: eine Datei, die Kapitel kennt die Seite vorher nicht,
    },
    nummer: { hoerspiel: 'Folge', hoerbuch: 'Kapitel', musik: 'Lied', geschichte: 'Geschichte' }, // Wort vor der Nummer (Design 7.3)
    dazu_wort: { // „3 neue Folgen“, bei Hörbuch „neue Teile“, bei Album „neue Lieder“ (Design 7.3 Karte b)
      hoerspiel: { eins: 'Folge', mehr: 'Folgen' }, hoerbuch: { eins: 'Teil', mehr: 'Teile' }, musik: { eins: 'Lied', mehr: 'Lieder' }, geschichte: { eins: 'Geschichte', mehr: 'Geschichten' },
    },
    dazu: '{dateien} → {anzahl} neue {wort} in „{name}“ ({nummern}).',
    dazu_eins: '{dateien} → 1 neue {wort} in „{name}“ ({nummern}).',
    dazu_offen: '{dateien} → noch nichts gewählt. Wähle ein Hörspiel, Buch oder Album.', // Prototyp
    einzeln_wort: { // „1 einzelnes Lied“, „5 einzelne Lieder“ (Design 7.3 Karte c)
      hoerspiel: { eins: 'einzelne Folge', mehr: 'einzelne Folgen' }, hoerbuch: { eins: 'einzelnes Hörbuch', mehr: 'einzelne Hörbücher' },
      musik: { eins: 'einzelnes Lied', mehr: 'einzelne Lieder' }, geschichte: { eins: 'einzelne Geschichte', mehr: 'einzelne Geschichten' },
    },
    einzeln: '{dateien} → {anzahl} {wort}{namen}.',
    sortieren: '{dateien} → ich sortiere nach den Angaben in den Dateien ein. Meine Vermutung: {vermutung}.', // Design 7.3 Karte e)
    vermutung_einzeln: { // „ein einzelnes Lied „…““ (Design 7.3 Karte e)
      hoerspiel: 'eine einzelne Folge „{name}“', hoerbuch: 'ein einzelnes Hörbuch „{name}“', musik: 'ein einzelnes Lied „{name}“', geschichte: 'eine einzelne Geschichte „{name}“',
    },
    neu_satz: '{dateien} → {neu}.',
  },
  // Fortschritt und Ergebnis (Design 7.3 Punkt 4)
  von_gruppe: '{anzahl} von {soll} Dateien', // Stufe B (Rest aus A-1c): eine Gruppe, in der noch Dateien fehlen
  titel_dateien: '{dateien}: {namen}', // „3 Dateien: 01 Der Hafen.mp3, 02 Die Karte.mp3 …“
  hochladen_eins: 'Wird hochgeladen … {prozent} %', // Design 7.3
  hochladen_mehr: 'Datei {nr} von {anzahl} wird hochgeladen … {prozent} %', // Design 7.3
  geprueft: 'Wird geprüft …', // Design 5.6a (Fortschrittsschritt „Wird geprüft …“)
  warten_auf_alle: 'Einsortiert wird erst, wenn alle {anzahl} Dateien da sind.', // Design 5.6, 7.3
  wartet: 'wartet', // Design 7.3 Punkt 7
  fortschritt: 'Fortschritt: {prozent} %', // neu, nicht im Design (Name des Balkens für Screenreader)
  schritte: { name: 'Schritte', hochladen: 'Hochladen', einsortieren: 'Einsortieren', fertig: 'Fertig' }, // Design 7.3 Punkt 4 (dreiteilige Leiste)
  einsortiert: 'Wird einsortiert …', // Design 7.3
  einsortiert_lange: 'Das dauert länger als sonst. Ob es einsortiert wurde, siehst du in der Bibliothek.', // neu, nicht im Design (Eingang meldet sich nach 30 Minuten nicht)
  marke: { fertig: 'fertig', ansehen: 'bitte ansehen', geht_nicht: 'geht nicht', fehlt: 'fehlt noch etwas', abgebrochen: 'abgebrochen' }, // Design 7.3 (Marken), „fehlt noch etwas“ und „abgebrochen“ neu, nicht im Design
  ansehen_titel: 'Bitte kurz ansehen.', // Design 5.3 / 7.3 Punkt 4 (3b)
  daraus: 'Daraus ist geworden: {was}', // Design 7.3 (3b)
  art_vorgeschlagen: 'Art: {art} (aus den Tags vorgeschlagen). Stimmt nicht? Im Eintrag „Art ändern“.', // Design 7.3 (3a, nur bei „Weiß nicht“)
  oeffnen: 'Öffnen', // Design 7.3 (3a)
  ansehen: 'Ansehen', // Design 7.3 (3b)
  richtig: 'Das ist richtig', // Design 7.3 (3b)
  anders: 'Anders einsortieren …', // Design 7.3 (3b, Punkt 10), Fähigkeit `einsortier_wunsch` (A11c)
  neu: { // A11c: dasselbe Blatt wie „Was lädst du hoch?“, nur für Dateien, die schon im Eingang liegen (Design 7.3 Punkt 10)
    titel: 'Was ist das?', // Design 7.3 Punkt 10
    zeile_nas: '{dateien} im Eingang vom NAS. Was ist das?', // Design 7.3 Punkt 10
    zeile: '{dateien} aus dem Eingang. Was ist das?', // neu, nicht im Design (Eintrag vom Handy)
    knopf: 'Neu einsortieren', // Design 7.3 Punkt 10
  },
  geht_nicht: 'Geht leider nicht.', // Design 7.3 (3c)
  liegt_noch: 'Liegt noch im Eingang:', // neu, nicht im Design (Status „teilweise“: ein Teil ist einsortiert, der Rest bleibt liegen; darunter Grund und Dateien)
  fehlt: {
    titel: 'Es fehlt noch eine Datei.', // Design 6.1 (gruppe_unvollstaendig), geteilt in Titel und Text
    text: '{angekommen} von {anzahl} Dateien sind angekommen. Wähle die fehlende Datei noch einmal. Kommt sie nicht, wird mit den vorhandenen einsortiert und mit „Bitte ansehen“ markiert.',
    knopf: 'Fehlende Datei wählen', // Design 5.6, 6.1
  },
  quelle: { nas: 'vom NAS', upload: 'vom Handy' }, // Design 7.3 Punkt 5 (`quelle` des Eintrags im Eingang, V-5)
  erledigte: { // Design 7.3 Punkt 5: „Erledigte ausblenden“ merkt nur das Gerät (ehrlich gesagt: „auf diesem Gerät“)
    aus: 'Erledigte ausblenden', zeigen: 'Erledigte zeigen',
    versteckt: { eins: '1 erledigter Eintrag ist ausgeblendet.', mehr: '{anzahl} erledigte Einträge sind ausgeblendet.' }, // neu, nicht im Design
  },
  geht_nicht_sonst: 'Das hat nicht geklappt. Versuche es später noch einmal, sonst frag {verwalter_akk}.', // neu, nicht im Design (Eintrag „geht nicht“ ohne bekannten Grund)
  unterbrochen: 'Unterbrochen. Wähle die Datei noch einmal.', // Design 7.3 Punkt 8
  abgebrochen: 'Abgebrochen. Es wurde nichts einsortiert.', // neu, nicht im Design
  abgebrochen_teil: 'Abgebrochen. {angekommen} von {anzahl} Dateien waren schon angekommen. Sie werden nach einiger Zeit mit „Bitte ansehen“ einsortiert.', // neu, nicht im Design
  andere_angekommen: 'Die anderen {angekommen} Dateien sind angekommen und werden nach einiger Zeit mit „Bitte ansehen“ einsortiert.', // neu, nicht im Design (eine Datei geht nicht, die Gruppe bleibt unvollständig)
  hochgeladen_ohne_eingang: 'Hochgeladen. Es wird gleich einsortiert.', // neu, nicht im Design (Backend ohne Fähigkeit `eingang`)
  abbrechen: 'Abbrechen', // Design 7.3 Punkt 7
  ergebnis: { // Design 7.3 (3a): was daraus geworden ist
    hoerbuch: 'Hörbuch „{name}“ · {anzahl}', musik: 'Album „{name}“ · {anzahl}', hoerspiel: 'Hörspiel „{name}“ · {anzahl}', geschichte: 'Geschichten „{name}“ · {anzahl}',
    hoerbuch_ohne_zahl: 'Hörbuch „{name}“', // AM26
    kapitel: { eins: 'ein Kapitel', mehr: '{anzahl} Kapitel' }, lieder: { eins: '1 Lied', mehr: '{anzahl} Lieder' }, folgen: { eins: '1 Folge', mehr: '{anzahl} Folgen' }, geschichten: { eins: '1 Geschichte', mehr: '{anzahl} Geschichten' },
    dazu: '„{name}“ · {nummern}', einzeln: '„{name}“ · {wort}', einzeln_mehr: '{anzahl} {wort} (jedes steht für sich)', nur_name: '„{name}“', mehrere: '{anzahl} Einträge, zum Beispiel „{name}“', // Teile neu, nicht im Design
  },
  bildschirm: UPLOAD.bildschirm_anlassen, // Design 5.6a, R17-4: nur während des Hochladens
};

// Rahmen der Seite (Design 3.1, 3.2, 6, 6.3): Reiter, Kopf, Zustände, Meldungen. Paket A6.
export const SEITE = {
  titel: 'Tobi Box',
  testtitel: 'Tobi Box (Test)',
  bereiche: 'Bereiche', // aria-label der Reiterleiste (Design 14)
  reiter: { start: 'Start', bibliothek: 'Bibliothek', tobies: 'Tobies', geraete: 'Geräte' },
  begruessung: { morgen: 'Guten Morgen', tag: 'Guten Tag', abend: 'Guten Abend', nacht: 'Gute Nacht' }, // Design 3.1
  suchen: 'Suchen',
  technik: 'Technik',
  hinzufuegen: 'Hinzufügen',
  schliessen: 'Schließen',
  ok: 'OK',
  zurueck: { bibliothek: '‹ Bibliothek', geraete: '‹ Geräte', tobies: '‹ Tobies', technik: '‹ Technik', start: '‹ Start', suche: '‹ Suche', gehoert: '‹ Gehört', serie: '‹ Zurück' }, // Design 3.2; Start, Suche, Gehört und Serie: Rückweg der Serienseite zu ihrer Herkunft (AM6)
  seiten: { // Überschriften der Unterseiten (Design 3.2, 5.4, 5.9, 7.1)
    suche: 'Suche', serie: 'Serie', hinzufuegen: 'Hinzufügen', anlernen: 'Tobie anlernen', tobie: 'Tobie', neu: 'Neuer Tobie',
    neu_warten: 'Neuer Tobie', neu_ziel: 'Neuer Tobie erkannt', neu_queue: 'Später auflegen', geben: 'Welcher Tobie soll das spielen?',
    box: 'Box', gehoert: 'Gehört', playlist: 'Playlist', technik: 'Technik', technik_boxen: 'Boxen',
    technik_speicher: 'Speicher und Netz', technik_liste: 'Liste und Sicherung', technik_tobies: 'Tobies',
    technik_meldungen: 'Meldungen', technik_einstellungen: 'Einstellungen', technik_box: 'Box', technik_online: 'Online-Suche',
  },
  laedt: 'Wird geladen …', // neu, nicht im Design (nur für Screenreader neben den Platzhaltern)
  fehler_laden: {
    titel: 'Die Seite konnte nichts laden.',
    text: 'Home Assistant antwortet gerade nicht. Warte kurz und versuche es noch einmal. Wenn es so bleibt, sag {verwalter_dat} Bescheid.',
    knopf: 'Noch einmal versuchen',
  }, // Design 6
  verbindung_weg: {
    titel: 'Keine Verbindung zu Home Assistant.',
    knopf: 'Jetzt neu laden',
  }, // Design 6
  liste_gesperrt: 'Änderungen sind gerade gesperrt. Bitte {verwalter_dat} Bescheid sagen.', // Design 6, für Nicht-Administratoren
  technik_nur_admin: 'Dieser Bereich ist nur für Administratoren. Wenn du etwas Technisches brauchst, frag {verwalter_akk}.', // Design 3.1
  veraltet: 'Die Seite ist veraltet. Bitte lade sie neu (am Handy: Seite nach unten ziehen oder Browser neu öffnen).', // Design 6
};

// Kacheln im Blatt „Was lädst du hoch?“ (Design 5.6): Titel, Zeile darunter, Satz für Screenreader.
export const KACHELN = {
  neu: {
    titel: 'Neu anlegen',
    zeile: 'Hörspiel, Buch, Album',
    satz: 'Alle Dateien gehören zusammen und werden etwas Neues.',
  },
  zu_vorhandenem: {
    titel: 'Zu Vorhandenem',
    zeile: 'Neue Folgen dazu',
    satz: 'Die Dateien werden neue Folgen in einem Hörspiel, das schon da ist.', // neu, nicht im Design
  },
  einzeln: {
    titel: 'Einzeln',
    zeile: 'Lied oder Folge für sich',
    satz: 'Jede Datei wird ein eigenes Lied oder eine eigene Folge.', // neu, nicht im Design
  },
  playlist: {
    titel: 'Playlist',
    zeile: 'Stufe C – Idee',
  },
  sortier_du: {
    titel: 'Sortier du',
    zeile: 'Ich lese die Angaben',
    satz: 'Ich lese die Angaben in den Dateien (Album, Interpret, Titel). Dateien, die zum selben Album gehören, bleiben zusammen. Passt etwas zu einem Hörspiel, das schon da ist, kommt es dort dazu. Wenn ich unsicher bin, steht danach „Bitte ansehen“ da, und du kannst es ändern.',
  },
};

// Start (Design 5.1, Paket A7). Reihen ohne Daten fehlen; hier stehen nur die Reihen, die die Daten der Stufe A hergeben.
export const START = {
  schnellzugriff: 'Schnellzugriff',
  reihen: {
    neu: 'Neu hinzugefügt',
    weiterhoeren: 'Am Handy weiterhören', // Stufe A-2 (Paket A7c), noch ohne Daten
    zuletzt_gehoert: 'Zuletzt auf den Boxen gehört', // Stufe B
    favoriten: 'Favoriten', // Stufe B (Design Stufe B 7: „Favoriten“ statt „Favoriten / Empfehlungen“)
  },
  pfeil: { zurueck: 'Zurück blättern', vor: 'Weiter blättern' }, // Pfeile am Computer bei Maus-Hover (AB5), zusätzlich zum Scrollen
  alle: 'Alle anzeigen', // ruhiger Link rechts im Reihenkopf (AB5)
};

// Bibliothek (Design 5.2, Paket A7): Kopf, Arten, Zählzeile, Blatt „Sortieren und Filter“, Nachladen.
// Zählwörter stehen als { eins, mehr } (Einzahl, Mehrzahl) mit dem Platzhalter {anzahl}.
export const BIB = {
  lupe: 'Suchen', // aria-label der Lupe in der Zeile „Bibliothek“
  arten_label: 'Art', // aria-label der Arten-Zeile
  arten: { alle: 'Alle', hoerspiel: 'Hörspiele', hoerbuch: 'Hörbücher', musik: 'Musik', geschichte: 'Geschichten' },
  anzahl: { eins: '{anzahl} Eintrag', mehr: '{anzahl} Einträge' },
  sortieren_filter: 'Sortieren und Filter',
  aktiv: '{anzahl} aktiv',
  mehr_laden: 'Mehr laden ({anzahl} weitere)',
  weitere_geladen: 'Weitere Einträge geladen.',
  ansicht: { label: 'Ansicht', raster: 'Raster', liste: 'Liste' }, // Umschalter am Computer (AB3, X32)
  blatt: {
    titel: 'Sortieren und Filter',
    sortieren: 'Sortieren',
    sortierung: { name: 'A bis Z', neu: 'Zuletzt hinzugefügt', angehoert: 'Zuletzt angehört', zuletzt_gehoert: 'Zuletzt gehört', meist_gehoert: 'Meist gehört' }, // Stufe B: „gehört“ = auf den Boxen und beim Reinhören, „angehört“ = eigenes Reinhören
    was: 'Was zeigen',
    was_wahl: { alle: 'Alles', sammlung: 'Nur Hörspiele, Bücher, Alben', einzeln: 'Nur Einzeltitel (einzelne Lieder und Folgen)' },
    alter: { titel: 'Alter', alle: 'Alle', fuer: 'Für ein Kind mit … Jahren', ohne: 'Ohne Altersangabe' }, // Altersfilter (Design 5.2): Fähigkeit `alter`
    nur: 'Nur zeigen',
    nur_wahl: { ohne_tobie: 'Ohne Tobie', neu: 'Neu (letzte 14 Tage)', pruefen: 'Bitte ansehen', favorit: 'Favoriten', online_vorschlag: 'Mit Vorschlag der Online-Suche', auf_boxen: 'Auf den Boxen', weggelassen: 'Weggelassen' }, // `online_vorschlag`: nur Administratoren mit Fähigkeit `online_suche`
    zuruecksetzen: 'Zurücksetzen',
    fertig: 'Fertig',
  },
};

// Zeilen, Kacheln und Cover (Design 5.2 Punkt 5, 4): Untertitel, Marke, Fortschritt.
export const ZEILE = {
  art: { hoerspiel: 'Hörspiel', hoerbuch: 'Hörbuch', musik: 'Musik', geschichte: 'Geschichten' },
  einzeln_art: { hoerspiel: 'Folge', hoerbuch: 'Hörbuch', musik: 'Lied', geschichte: 'Geschichte' },
  einzeln: 'einzeln',
  folgen: { eins: '{anzahl} Folge', mehr: '{anzahl} Folgen' },
  kapitel: { eins: '{anzahl} Kapitel', mehr: '{anzahl} Kapitel' },
  lieder: { eins: '{anzahl} Lied', mehr: '{anzahl} Lieder' },
  geschichten: { eins: '{anzahl} Geschichte', mehr: '{anzahl} Geschichten' },
  dauer: { sek: 'Sek.', min: 'Min.', std: 'Std.' },
  bitte_ansehen: 'bitte ansehen',
  tobies: { eins: '{anzahl} Tobie', mehr: '{anzahl} Tobies' },
  fertig: 'Fertig gehört',
  rest: 'noch {dauer}',
  fortschritt: 'Fortschritt',
};

// Suchansicht (Design 5.2, Runde 13 X16: Tobies zuerst).
export const SUCHE = {
  feld: 'Hörspiel, Lied, Folge oder Tobie',
  label: 'Suchen',
  zurueck: 'Zurück zur Bibliothek',
  mindestens: 'Tippe mindestens 2 Buchstaben.',
  vorschlaege: 'Vorschläge',
  gefunden: 'Gefunden: {tobies}, {sammlungen}, {folgen}',
  tobies: { eins: '{anzahl} Tobie', mehr: '{anzahl} Tobies' },
  sammlungen: { eins: '{anzahl} Sammlung', mehr: '{anzahl} Sammlungen' },
  folgen: { eins: '{anzahl} Folge oder Lied', mehr: '{anzahl} Folgen und Lieder' },
  gruppen: { tobies: 'Tobies', sammlungen: 'Hörspiele, Bücher, Alben', folgen: 'Folgen und Lieder' },
  weitere: '… und {anzahl} weitere.',
  spielt: 'spielt „{ziel}“',
  spielt_aus: 'spielt „{ziel}“ aus „{serie}“',
  einzeltitel: 'Einzeltitel',
  tobie_bearbeiten: '{tobie} bearbeiten',
  aktionen: { gute_nacht: 'Gute Nacht', status: 'Status' }, // neu, nicht im Design (Ziel „Aktion“ eines Tobies)
};

// Fehlertext zu einem Code. werte: Platzhalterwerte, optional admin: true.
// Für Administratoren steht bei unbekannten Codes und Standardtexten der Code dahinter.
export function fehlerText(code, werte = {}) {
  const bekannt = typeof code === 'string' && Object.prototype.hasOwnProperty.call(FEHLER, code);
  const text = fuellen(bekannt ? FEHLER[code] : FALLBACK, werte);
  if (werte.admin && (!bekannt || FEHLER[code] === FALLBACK)) return `${text} (Code: ${code})`;
  return text;
}

// Steht die Nummer schon im Namen („Folge 1: Der Schatz“, „1. Der Schatz“, „01 - Der Schatz“)? Dann darf der Satz sie nicht noch
// einmal davorsetzen (AB4: sonst „Folge 1: Folge 1: Der Schatz“). Die Anzeige einer Folge ist der Name aus den Dateien oder dem Ordner.
export function beginntMitNummer(name, nummer) {
  const n = Number(nummer);
  if (!Number.isInteger(n)) return false;
  return new RegExp(`^\\s*(?:(?:folge|episode|nr\\.?|teil|kapitel|lied|track)\\s*#?0*${n}(?![0-9])|0*${n}(?:\\s*[:.)–—-]|\\s*$))`, 'i').test(String(name ?? ''));
}

// Ladeschutz, 02.12. (Design Akku-Ladeschutz 6): „lädt“ nur, wenn die Box `laedt = true` meldet. Strom am Eingang (`lader`) mit
// `laedt` = false oder null heißt „am Strom“. Fehlt `laedt` ganz (alte Box), bleibt die heutige Anzeige („lädt“ bei Strom).
// Gibt 'laedt', 'strom' oder 'nichts' zurück.
export function akkuArt(lader, laedt) {
  if (laedt === true) return 'laedt';
  if (lader === true) return laedt === undefined ? 'laedt' : 'strom';
  return 'nichts';
}

// `status.still.grund` -> Schlüssel in STATUS; ein unbekannter Grund (neuere Box) ändert den Satz nicht
const STILL_SAETZE = { ohne_zuordnung: 'still_ohne_zuordnung', gesperrt: 'still_gesperrt', fehlt: 'still_fehlt', luecke: 'still_luecke' };

// Satz, Nebentext und Warnung für eine Box-Karte (Design 5.1.1).
// box: { anzeige, online (true|false|null), zustand, serie, folge, folge_nummer,
//        akku_prozent, lader, laedt (true|false|null|fehlt), zeit_letzte_meldung, konfig_stand, abweichung_min,
//        figur_liegt (true|false|fehlt), folge_fertig (true|false|fehlt; Folge fertig 10.12., Nr 5a: `pausiert` + `true` zählt als `bereit`, `still` geht vor),
//        netz ('home'|'hotspot'|'offline'|fehlt),
//        still ({ grund: 'ohne_zuordnung'|'gesperrt'|'fehlt'|'luecke' } oder fehlt; `serie` = Name aus der eigenen Bibliothek, sonst leer) }
export function statusSatz(box = {}) {
  const anzeige = box.anzeige || DEFAULT.box;
  const serie = box.serie || '';
  const prozent = box.akku_prozent;
  const art = akkuArt(box.lader, box.laedt);
  const akkuSatz = art === 'laedt' ? STATUS.akku_laedt : art === 'strom' ? STATUS.akku_am_strom : STATUS.akku;
  const konfigWartet = box.konfig_stand !== undefined && box.konfig_stand !== 'aktuell'
    && (box.online === false || (box.abweichung_min ?? 0) > 5);
  const nebe = [];
  const akku = (satz) => (typeof prozent === 'number' ? fuellen(satz, { prozent }) : '');

  if (box.online === null || box.online === undefined) {
    return { lage: 'nie_gemeldet', satz: fuellen(STATUS.nie_gemeldet, { anzeige }), nebentext: '', warnung: false };
  }

  let lage;
  let satz;
  let warnung = false;
  if (box.online === false) {
    lage = 'offline';
    satz = fuellen(STATUS.offline, { anzeige });
    if (box.zeit_letzte_meldung) {
      nebe.push(typeof prozent === 'number'
        ? fuellen(STATUS.zuletzt, { zeit: box.zeit_letzte_meldung, prozent })
        : fuellen(STATUS.zuletzt_ohne_akku, { zeit: box.zeit_letzte_meldung }));
    }
  } else if (box.zustand !== 'herunterfahren' && STILL_SAETZE[box.still?.grund]) {
    lage = 'still';
    const grund = box.still.grund;
    satz = (grund === 'fehlt' || grund === 'luecke') && !serie
      ? fuellen(grund === 'luecke' ? STATUS.still_luecke_ohne_serie : STATUS.still_fehlt_ohne_serie, { anzeige })
      : fuellen(STATUS[STILL_SAETZE[grund]], { anzeige, serie });
    if (grund === 'luecke' && box.netz === 'offline') nebe.push(STATUS.luecke_nicht_im_wlan);
    nebe.push(akku(akkuSatz));
  } else if (box.zustand === 'spielt') {
    lage = 'spielt';
    if (serie) {
      const folge = box.folge_nummer !== undefined && box.folge_nummer !== null && !beginntMitNummer(box.folge, box.folge_nummer)
        ? fuellen(STATUS.folge_mit_nummer, { nummer: box.folge_nummer, folge: box.folge || '' })
        : fuellen(STATUS.folge_ohne_nummer, { folge: box.folge || '' });
      satz = fuellen(STATUS.spielt, { anzeige, serie, folge });
    } else {
      satz = fuellen(STATUS.spielt_ohne_serie, { anzeige });
    }
    nebe.push(akku(akkuSatz));
  } else if (box.zustand === 'pausiert' && box.folge_fertig !== true) { // folge_fertig: Zweig `bereit` weiter unten (Nr 5a)
    lage = 'pausiert';
    satz = serie ? fuellen(STATUS.pausiert, { anzeige, serie }) : fuellen(STATUS.pausiert_ohne_serie, { anzeige });
    nebe.push(akku(akkuSatz));
  } else if (box.zustand === 'herunterfahren') {
    lage = 'herunterfahren';
    satz = fuellen(STATUS.herunterfahren, { anzeige });
  } else {
    lage = 'bereit';
    const nachFolge = ['beendet', 'gehalten', 'unbekannt'].includes(box.zustand);
    if (nachFolge && box.figur_liegt === true) satz = fuellen(box.zustand === 'beendet' ? STATUS.beendet_liegt : STATUS.bereit_liegt, { anzeige });
    else if (nachFolge && (box.figur_liegt === undefined || box.figur_liegt === null)) satz = fuellen(STATUS.bereit_ohne_angabe, { anzeige });
    else satz = fuellen(STATUS.bereit, { anzeige });
    nebe.push(akku(akkuSatz));
  }

  // Akku ≤ 20 % ohne Laden: orange Warnung statt des normalen Akkutexts (Design 5.1.1).
  if (lage !== 'offline' && lage !== 'herunterfahren' && typeof prozent === 'number' && prozent <= 20 && box.lader !== true) { // nur `lader`, nicht `laedt` (Ladeschutz, 02.12.)
    warnung = true;
    nebe[nebe.length - 1] = fuellen(STATUS.akku_fast_leer, { prozent });
  }
  if (lage === 'herunterfahren') nebe.length = 0;
  if (konfigWartet) nebe.push(STATUS.konfig_wartet);

  return { lage, satz, nebentext: nebe.filter(Boolean).join(' '), warnung };
}

// Technik (nur Administratoren; Design 5.9 und 9, Pakete A12/A13). Die alte Komponente `tobibox-panel` bringt ihre eigenen
// Texte mit (eingebettet, `bereich`); hier stehen die Texte der neuen Seiten und Karten.
export const TECHNIK = {
  titel: 'Technik',
  eingang: 'Eingang im Detail',
  abbrechen: 'Abbrechen',
  schliessen: 'Schließen',
  zeilen: { // Muster X10: große Zeile mit Pfeil; Reihenfolge wie im Design 5.9
    boxen: { titel: 'Boxen', zeile: 'Zustand, Sync und Meldungen je Box' },
    speicher: { titel: 'Speicher und Netz', zeile: 'Eingang, Papierkorb, Bibliothek aufräumen' },
    liste: { titel: 'Liste und Sicherung', zeile: 'Stand der Liste, Export, frühere Stände' },
    tobies: { titel: 'Tobies', zeile: 'Kennung von Hand, Lernmodus, Zuordnungen' },
    meldungen: { titel: 'Meldungen', zeile: 'Protokoll der Boxen mit Codes' },
    einstellungen: { titel: 'Einstellungen', zeile: 'Zeitzone, Lesezeichen-Tage, Gute Nacht' },
  },
  box: { // Zeilen der Boxen und Box-Seite
    online: 'online', offline: 'offline', unbekannt: 'noch nie gemeldet',
    stand: { aktuell: 'Liste aktuell', veraltet: 'Liste veraltet', voraus: 'Box hat neueren Stand', unbekannt: 'Stand unbekannt' },
    unbekannte_box: 'Diese Box gibt es nicht (mehr).',
    alle: 'Alle Boxen im Detail',
    lernmodus: { titel: 'Lernmodus starten …', zeile: 'Steht unter „Tobies“.' },
    update: { // Box-Update (U3, Design box-update.md 6): Karte auf der Box-Seite, nur mit der Fähigkeit `update`
      titel: 'Aktualisierung',
      version: 'Version {version} ({commit})', version_ohne_commit: 'Version {version}', version_unbekannt: 'Version unbekannt',
      verfuegbar: 'Verfügbar: {version}', verfuegbar_unbekannt: 'Verfügbar: unbekannt',
      hinweis: { // warum der Knopf grau ist oder fehlt (CU3-11, B-236)
        offline: 'Die Box ist gerade nicht erreichbar.',
        github_unbekannt: 'HA weiß gerade nicht, ob es eine neue Version gibt. Das wird in ein paar Minuten noch einmal geprüft.',
        aktuell: 'Die Box hat schon die neueste Version.',
        fehlgeschlagen: 'Die Version {version} hat auf dieser Box schon einmal nicht geklappt und wird nicht noch einmal angeboten. Sobald es eine neuere gibt, geht es wieder.',
      },
      knopf: 'Aktualisieren', gesendet: 'Das Update wurde an die Box geschickt. Den Fortschritt siehst du hier.',
      zustand: { // Texte je Zustand (Tabelle in Abschnitt 6); `zurueck` steht dort nicht und meldet nur, was gerade passiert
        laeuft: 'Wird geladen … (die Box spielt weiter)',
        testing: 'Wird geprüft …',
        zurueck: 'Wird zurückgesetzt …',
        ok: 'Aktualisiert auf {version}',
        failed_vorher: 'Update nicht möglich: {grund}',
        failed_zurueck: 'Zurück auf {version}: {grund}',
        failed_vorher_ohne_grund: 'Update nicht möglich.',
        failed_zurueck_ohne_grund: 'Zurück auf {version}.',
      },
    },
  },
  warnband: { // Admin-Warnleisten, Design 5.9 letzter Punkt (Texte wie in der alten Seite)
    leer_neu: { titel: 'Die Liste der Tobies ist leer.', text: 'Der Speicher in HA ist leer, obwohl es schon einmal eine Liste gab. Bis du entscheidest, ändert sich nichts an den Boxen.', aus_export: 'Aus dem Export holen', neu: 'Mit leerer Liste neu beginnen' },
    export_neuer: { titel: 'Der Export auf dem NAS ist neuer als der Stand in HA.', text: 'HA wurde wohl aus einer Sicherung zurückgespielt. Bis du entscheidest, ändert sich nichts an den Boxen.', aus_export: 'Aus dem Export holen', neu: 'Stand von HA behalten' },
    export_fehlt: { titel: 'Die Sicherung auf dem NAS fehlt.', text: 'Der Export konnte nicht geschrieben werden.' },
    box_voraus: { titel: 'Die Box {box} hat einen neueren Stand als HA.', text: 'Bitte „Liste neu ausrollen“ oder den Export holen.', neu: 'Liste neu ausrollen', aus_export: 'Aus dem Export holen' },
    global: 'Die Liste der Tobies braucht eine Entscheidung.', global_link: 'Zu „Liste und Sicherung“', // oben auf allen Seiten, nur Administratoren
  },
  liste: { // Blätter zu den Warnleisten und zu den früheren Ständen
    export_titel: 'Aus dem Export holen?',
    export_zeile: 'Stand {revision}, gesichert am {zeit}, {zuordnungen}.',
    export_ja: 'Aus dem Export holen',
    export_keiner: 'Es gibt keinen Export auf dem NAS.',
    neu_titel: 'Liste neu beginnen?',
    neu_leer: 'Alle Tobies verlieren ihre Zuordnung.',
    neu_behalten: 'Der Stand von HA wird an alle Boxen verteilt. Der Export auf dem NAS wird dabei neu geschrieben.',
    neu_ausrollen: 'Die Liste wird mit neuem Stand an alle Boxen verteilt.',
    neu_ja: 'Ja, neu ausrollen',
    erledigt: 'Die Liste ist neu verteilt.',
    staende: {
      titel: 'Frühere Stände ansehen',
      leer: 'Es gibt noch keine früheren Stände.', zeile: 'Stand {nr} · {zeit} · {zuordnungen}', zeile_ohne_zeit: 'Stand {nr} · {zuordnungen}',
      blatt: 'Stand {nr} ansehen', fenster: { eins: '1 Leise-Zeit', mehr: '{anzahl} Leise-Zeiten' }, zurueck: 'Diesen Stand zurückspielen', zurueck_titel: 'Stand {nr} zurückspielen?',
      zurueck_text: 'Die Liste wird durch diesen Stand ersetzt und an alle Boxen verteilt. Der jetzige Stand bleibt als früherer Stand erhalten.',
      zurueck_ja: 'Ja, zurückspielen', gemacht: 'Stand {nr} ist zurückgespielt.',
    },
  },
  zuordnungen: { eins: '1 Zuordnung', mehr: '{anzahl} Zuordnungen' },
  aufraeumen: { // Karte „Bibliothek aufräumen“ (Design 5.9)
    titel: 'Bibliothek aufräumen',
    einlesen: 'Medien neu einlesen', einlesen_gemacht: 'Das NAS wird gerade eingelesen.', einlesen_laeuft: 'Das Einlesen läuft schon.',
    cover: 'Cover aus den Dateien neu lesen', cover_text: 'Liest die Bilder aller Einträge aus den Dateien noch einmal. Online-Cover und eigene Fotos bleiben, wie sie sind.', // nur im Bestätigungsblatt (vor der Aktion), nicht mehr auf der Karte; Design Online-Suche 10 (GR-17)
    cover_titel: 'Cover aus den Dateien neu lesen?', cover_ja: 'Ja, neu lesen', cover_gemacht: 'Das Einlesen der Cover läuft. Das dauert ein paar Minuten.',
    hoerkopien_schlange: '{dateien} von höchstens {dateien_max} Dateien · {gb} von höchstens {gb_max} GB', // Zähler der Warteschlange (Design 5.9, 14.8)
    hoerkopien: 'Hörkopien neu erzeugen', hoerkopien_gemacht: { eins: '1 Folge wartet auf eine neue Hörkopie.', mehr: '{anzahl} Folgen warten auf eine neue Hörkopie.' },
    boxkopien_schlange: { eins: 'Für die Boxen vorbereiten: 1 Folge wartet ({gb} GB)', mehr: 'Für die Boxen vorbereiten: {anzahl} Folgen warten ({gb} GB)' }, // Zähler der Schlange `boxkopie` (Schneller Start, `hello.grenzen.boxkopie_schlange`; ohne Höchstwerte). Ein Auftrag ist eine Folge (lange Einzeldatei oder Ordner-Folge, Start mit Polster 6.2); `dateien` im Vertrag zählt Aufträge, die GB die Summe aller Tracks
    boxkopien: 'Box-Kopien neu erzeugen', boxkopien_gemacht: { eins: '1 Folge wartet auf eine neue Box-Kopie.', mehr: '{anzahl} Folgen warten auf eine neue Box-Kopie.' }, // Befehl 45 mit `kopie: "box"`: derselbe Knopf wie „Hörkopien neu erzeugen“
    boxkopien_leer: 'Für die Boxen vorbereiten: nichts in Arbeit', // Schlange leer
    boxkopien_grund: { // `hello.grenzen.boxkopie_grund` (P51); kein Wert (`null`): alles möglich, nichts zu zeigen
      kein_ffprobe: 'Vorbereiten für die Boxen ist nicht möglich: ffprobe fehlt.',
      kein_segment: 'Vorbereiten für die Boxen ist nicht möglich: ffmpeg fehlt oder kann nicht in Stücke teilen.',
      kein_silencedetect: 'Vorbereiten für die Boxen ist nicht möglich: ffmpeg kann keine Pausen finden.',
      nur_schneiden: 'Vorbereiten für die Boxen schneidet nur, ohne neu zu kodieren (ffmpeg ohne libmp3lame).',
    },
  },
  korb: {
    titel: 'Papierkorb', anzahl: { eins: '1 Eintrag', mehr: '{anzahl} Einträge' }, summe: '{anzahl} · {groesse}',
    punkt: 'Neu im Papierkorb', // Screenreader am Punkt des Technik-Symbols (AC3)
    neu: { // Hinweis oben in „Technik › Speicher“ (AC3)
      titel: 'Neu im Papierkorb:', zeile: '{name} hat „{anzeige}“ am {zeit} hineingelegt.', zeile_ohne_name: '„{anzeige}“ am {zeit}.',
      weitere: { eins: 'Dazu 1 weiterer Eintrag.', mehr: 'Dazu {anzahl} weitere Einträge.' },
    },
    typ: { folge: 'Folge', serie: 'Eintrag', eingang: 'Eingang' },
    aus: 'aus „{serie}“', dateien: { eins: '1 Datei', mehr: '{anzahl} Dateien' },
    geloescht: 'gelöscht am {zeit}', geloescht_von: 'gelöscht am {zeit} von {name}', tippen: 'Tippen zum Wiederherstellen',
    wiederherstellen: '{name} wiederherstellen', wieder_da: '„{name}“ ist wieder da.',
    letzte_stunde: 'Letzte Stunde zurückholen', letzte_stunde_titel: 'Die letzte Stunde zurückholen?',
    letzte_stunde_text: 'Alles, was in der letzten Stunde in den Papierkorb kam, wird wiederhergestellt.',
    letzte_stunde_ja: 'Ja, zurückholen',
    letzte_stunde_gemacht: { eins: '1 Eintrag zurückgeholt.', mehr: '{anzahl} Einträge zurückgeholt.' },
    letzte_stunde_nichts: 'In der letzten Stunde kam nichts in den Papierkorb.',
    uebersprungen: { eins: '1 Eintrag ging nicht und liegt noch im Papierkorb.', mehr: '{anzahl} Einträge gingen nicht und liegen noch im Papierkorb.' },
    leeren: 'Papierkorb leeren …', leeren_titel: 'Papierkorb leeren?', leeren_text: 'Das löscht {anzahl} ({groesse}) für immer. Danach kann niemand sie zurückholen.',
    leeren_ja: 'Ja, für immer löschen', geleert: 'Der Papierkorb ist leer.',
    serie_waehlen: 'In welches Hörspiel soll die Folge?', serie_text: 'Das ursprüngliche gibt es nicht mehr.',
    mehr: 'Mehr laden', alle: 'Alle {anzahl} zeigen', weniger: 'Weniger zeigen', // BB2: die Karte zeigt zuerst die neuesten 5
  },
  verlauf: { // Karte „Verlauf“ auf der Box-Seite (Stufe B, Design 7; nur mit Fähigkeit `gehoert`)
    titel: 'Verlauf',
    zeitraum: 'Zeitraum', tage: { 7: '7 Tage', 30: '30 Tage' },
    akku: 'Akku',
    akku_kurve: 'Akku der letzten {tage} Tage: zwischen {min} und {max} Prozent, zuletzt {zuletzt} Prozent.',
    akku_keine: 'Für diese Box gibt es keine Akku-Werte.',
    akku_leer: 'In diesem Zeitraum gibt es keine Akku-Werte.',
    achse: 'Prozent',
    ladevorgaenge: 'Ladevorgänge', laufzeit: 'Laufzeit je Ladung', verworfen: 'Verworfene Hördaten',
    laedt_noch: 'läuft noch', keine: 'Keine im Zeitraum.',
    spalte: { tag: 'Tag', niedrigster: 'niedrigster Stand', hoechster: 'höchster Stand', beginn: 'Beginn', ende: 'Ende', dauer: 'Dauer', von: 'Von', bis: 'Bis', zeit: 'Zeit', gesamt: 'Insgesamt' },
    tabelle: 'Zahlen als Tabelle',
    laufzeit_zeile: 'Akku hielt {dauer}',
    verworfen_keine: 'Es wurden keine Hördaten verworfen.',
    verworfen_satz: { eins: '1 Eintrag der Hördaten ging auf der Box verloren, weil der Speicher voll war.', mehr: '{anzahl} Einträge der Hördaten gingen auf der Box verloren, weil der Speicher voll war.' },
    weitere: 'Der Verlauf ist gekürzt: es gibt mehr Einträge als hier stehen.',
    mehr: 'Alle zeigen', weniger: 'Weniger zeigen',
  },
  hoerdaten: { // Karte „Hördaten“ in „Speicher und Netz“ (Stufe B, Design 7; nur mit Fähigkeit `gehoert`)
    titel: 'Hördaten',
    welche: 'Welche Daten?',
    quelle: { alle: 'Alle Hördaten', boxen: 'Alle Boxen', reinhoeren: 'Reinhören am Handy und Computer' },
    sichern: 'Als Tabelle sichern',
    sichern_gemacht: 'Die Tabelle wird geladen.',
    loeschen: 'Löschen …',
    loeschen_titel: 'Hördaten löschen?',
    loeschen_text: { eins: 'Es wird 1 Eintrag gelöscht: {was}. Das lässt sich nicht rückgängig machen.', mehr: 'Es werden {anzahl} Einträge gelöscht: {was}. Das lässt sich nicht rückgängig machen.' },
    loeschen_wort: 'Zum Bestätigen tippe das Wort LÖSCHEN.',
    loeschen_label: 'Bestätigung',
    loeschen_ja: 'Endgültig löschen',
    loeschen_nichts: 'Da ist nichts zu löschen.',
    geloescht: { eins: '1 Eintrag gelöscht.', mehr: '{anzahl} Einträge gelöscht.' },
    wort: 'LÖSCHEN',
    person: 'Person: {name}', box: 'Box: {name}',
  },
};

// Seite „Geräte“ und Box-Detailseite (Design 3.4, 5.1.1, 5.1.2, Paket A7b). Sätze der Status-Karte stehen in STATUS.
export const GERAETE_SEITE = {
  boxen_label: 'Boxen', // neu, nicht im Design (aria-label der Liste der Karten)
  box_nicht_da: 'Diese Box gibt es nicht mehr.', // neu, nicht im Design
  zu_den_geraeten: 'Zu den Geräten', // neu, nicht im Design
  box: {
    verbindung: 'Verbindung', // Design 5.1.2
    online: 'online',
    aus: 'aus, zuletzt gesehen {zeit}',
    aus_ohne_zeit: 'aus oder nicht im WLAN', // neu, nicht im Design
    nie: 'noch nicht gemeldet', // neu, nicht im Design
    akku: 'Akku',
    akku_laedt: '{prozent} %, lädt',
    akku_am_strom: '{prozent} %, am Strom', // Ladeschutz, 02.12.
    akku_ohne_laden: '{prozent} %',
    ladeschutz: {
      label: 'Ladeschutz (lädt nur bis etwa 80 %)', // Ladeschutz, 02.12. (Design Akku-Ladeschutz 6)
      an: 'An',
      aus_24h: '24 Stunden aus',
      aus: 'Aus',
      aus_bis_heute: 'Aus bis heute, {uhr} Uhr, dann wieder an.',
      aus_bis_morgen: 'Aus bis morgen, {uhr} Uhr, dann wieder an.',
      aus_bis_datum: 'Aus bis {datum}, {uhr} Uhr, dann wieder an.', // neu, nicht im Design (nur falls `bis` nicht heute oder morgen liegt)
      uebernommen_offline: 'Wird übernommen, sobald {anzeige} online ist.',
      noch_nicht: 'Noch nicht übernommen.',
      meldet_nicht: '{anzeige} meldet den Ladeschutz nicht.',
      notregel: 'Ladeschutz ausgesetzt: Der Akku wurde am Strom leerer. Bitte ansehen.',
    },
    akku_unbekannt: '–', // Vertrag 2089: was fehlt, lässt die Seite weg oder zeigt „–“
    laeuft: 'Läuft gerade',
    nichts: 'nichts',
    technik: 'Technik', // Überschrift, Design 5.1.2
    technik_link: 'Technik zu dieser Box',
  },
  zeit: { heute: 'heute um {uhr}', gestern: 'gestern um {uhr}', sonst: 'am {datum} um {uhr}' }, // Design 5.1.1 („heute um 18:40“)
};

// Abschnitt „Abends“ (Design 5.8): Gute Nacht und Leise-Zeiten als Wochenansicht.
export const ABENDS = {
  titel: 'Abends',
  gute_nacht: {
    titel: 'Gute Nacht',
    timer: 'Die Box spielt noch',
    minuten: '{minuten} Min.',
    eingestellt: 'Eingestellt: {minuten} Min.', // gespeicherter Wert ist keine Schnellwahl (AB7)
    eingestellt_minute: 'Eingestellt: {minuten} Minute', // Einzahl (B3)
    hat_tobie: 'Ein Tobie spielt die Gute-Nacht-Karte.',
    kein_tobie: 'Noch kein Gute-Nacht-Tobie.',
    anlegen: 'So legst du einen an',
    anlegen_titel: 'So legst du einen Gute-Nacht-Tobie an', // neu, nicht im Design (Titel des Blatts)
    anlegen_text: 'Wähle unter „Tobies“ „+ Neuer Tobie“ und unten die „Gute-Nacht-Karte“. Oder tippe unter „Tobies“ einen Tobie an, der schon etwas spielt, und wähle unten die „Gute-Nacht-Karte“.',
  },
  leise: {
    titel: 'Leise-Zeiten',
    jetzt_leiser: 'Jetzt: leiser bis {bis}',
    jetzt_still: 'Jetzt: still bis {bis}',
    jetzt_normal: 'Jetzt: normale Lautstärke, die nächste Leise-Zeit beginnt um {von}',
    jetzt_normal_ohne: 'Jetzt: normale Lautstärke', // Prototyp v9
    neu: 'Leise-Zeit', // Knopf „+ Leise-Zeit“, das Plus ist ein Symbol
    still: 'Still',
    leiser: 'Leiser',
    marke_jetzt: 'jetzt',
    heute: ' (heute)', // nur für Screenreader
    leer: 'Keine Leise-Zeiten.',
    wochenansicht: 'Leise-Zeiten der Woche', // neu, nicht im Design (aria-label)
    tage: { 1: 'Mo', 2: 'Di', 3: 'Mi', 4: 'Do', 5: 'Fr', 6: 'Sa', 7: 'So' },
    abschnitt: '{tag}, {von} bis {bis}, {wirkung}, bearbeiten', // Design 5.8
    fortsetzung: '{tag}, von {vontag} bis {bis}, {wirkung}, bearbeiten', // Design 5.8
    wirkung_still: 'still',
    wirkung_leiser: 'leiser, höchstens {grenze} %',
    jeden_tag: 'Jeden Tag',
  },
  blatt: {
    titel_neu: 'Neue Leise-Zeit',
    titel_aendern: 'Leise-Zeit ändern',
    tage: 'An diesen Tagen',
    schnell_label: 'Schnellwahl', // neu, nicht im Design (aria-label)
    so_do: 'So–Do',
    fr_sa: 'Fr, Sa',
    von: 'Von',
    bis: 'Bis',
    ueber_mitternacht: 'Geht bis zum nächsten Morgen.',
    was: 'Was soll die Box tun?',
    grenze: 'Höchste Lautstärke: {prozent} %',
    still_hinweis: 'Die Box spielt nicht. Ein leiser Ton zeigt, dass der Tobie erkannt wurde.',
    kein_tag_hinweis: 'Wähle mindestens einen Tag.', // neu, nicht im Design
    speichern: 'Speichern',
    abbrechen: 'Abbrechen',
    loeschen: 'Diese Leise-Zeit löschen …',
    loeschen_titel: 'Leise-Zeit löschen?',
    loeschen_text: '{tage}, {von} bis {bis} wird gelöscht. Danach spielt die Box in dieser Zeit in normaler Lautstärke.',
    loeschen_knopf: 'Löschen',
  },
  meldung: {
    gespeichert: 'Gespeichert.', // Design 5.8
    geloescht: 'Gelöscht.',
    kein_tag: 'Bitte mindestens einen Tag wählen.',
    von_gleich: '„Von“ und „Bis“ dürfen nicht gleich sein.',
    zu_viele: 'Es gibt schon 32 Leise-Zeiten. Lösche zuerst eine.', // neu, nicht im Design (Prüfregel: höchstens 32)
  },
};

// Serienseite (Design 5.3, 5.9, 10; Paket A8): Kopf, Folgenliste, Menüs, Rückfragen. Ohne Player, ohne „Gespielt von“ (A9).
// Zählwörter stehen als { eins, mehr }. Platzhalter: name, titel, ziel, anzahl, prozent, dauer, namen, art, suchwort.
export const SERIE = {
  zurueck: '‹ Bibliothek', // Design 3.2
  mehr_zu: 'Mehr zu {titel}', // aria-label der Knöpfe „⋯“
  mehr: 'Mehr', // sichtbarer Text des Knopfs im großen Kopf am Computer (AB3)
  spalten: { nr: 'Nr.', titel: 'Titel', dauer: 'Dauer' }, // Kopfzeile der Folgenliste am Computer (AB3)
  weg: { satz: 'Das gibt es nicht mehr.', link: 'Zurück zur Bibliothek' }, // Prototyp (serie/get: serie_nicht_gefunden)
  tobies_unklar: 'Das geht gerade nicht. Bitte die Seite neu laden.', // neu, nicht im Design (Backend meldet Tobies, die Seite sieht keine)
  abschnitt: { hoerspiel: 'Folgen', hoerbuch: 'Hörbuch', musik: 'Lieder', geschichte: 'Geschichten' }, // Design 5.3 (ein Hörbuch aus einer Folge mit Kapiteln: KAPITEL.abschnitt)
  groesse: '{mb} MB', // B-068: Größe der Folge (Summe der Dateien, `groesse_bytes` des Folge-Objekts)
  kapitel: '{anzahl} Kapitel', // Ordner-Folgen: „2:19 · 14 Kapitel“
  suchen: { label: 'In diesem Eintrag suchen', platzhalter: 'Hier suchen' }, // Design 5.3 (ab 20 Folgen)
  keine_treffer: 'Nichts gefunden zu „{suchwort}“.', // neu, nicht im Design
  suche_loeschen: 'Suche löschen', // neu, nicht im Design
  leer: { satz: 'In „{name}“ ist nichts mehr drin.', knopf: 'Hinzufügen' }, // neu, nicht im Design (leere Folgenliste)
  ansehen: { // Design 5.3 „Falls zu prüfen“
    titel: 'Bitte kurz ansehen.',
    grund_sonst: 'Beim Einsortieren war etwas unsicher. Schau kurz, ob Name und Art stimmen.', // neu, nicht im Design
    richtig: 'Das ist richtig',
    stimmt_nicht: 'Das stimmt nicht',
    danke: 'Danke, ist erledigt.', // Prototyp
  },
  stimmt_nicht: { // Prototyp (Blatt „Was soll passieren?“); erster Punkt „Anders einsortieren …“ (A11c)
    titel: 'Was soll passieren?',
    satz: 'Das Einsortieren hat „{name}“ nicht richtig erkannt. Du kannst es korrigieren. Nichts geht endgültig verloren.',
  },
  menue: { // Design 5.3 (Menü des Eintrags und der Folge)
    anders: 'Anders einsortieren …', // Design 5.3 („Das stimmt nicht“, erster Punkt; A11c)
    name: 'Name ändern',
    cover: 'Cover ändern', // Design 5.3, 5.5
    art: 'Art ändern',
    reihenfolge: 'Reihenfolge ändern',
    zusammen: 'Mit anderem zusammenführen …',
    papierkorb: 'In den Papierkorb …',
    verschieben: 'In anderes verschieben …',
    folge_papierkorb: 'Papierkorb …',
    dateien: 'Dateien in diesen Eintrag', // Design 5.6 / 7.3 (Menü des Eintrags; öffnet gleich die Vorschau „Zu Vorhandenem“)
    hoerkopie: 'Hörkopie neu erzeugen', // A8d, nur Administratoren, wenn eine Folge `hoerkopie.zustand = fehler` hat (Design 5.9, 10.2)
    hoerkopie_gemacht: { eins: '1 Folge wartet auf eine neue Hörkopie.', mehr: '{anzahl} Folgen warten auf eine neue Hörkopie.' },
  },
  keine_probe: { // AM27: nur Administratoren, Folgenzeile bei `hoerkopie.zustand = fehler`; kurz, ohne Erklärsatz (AM16). Gründe: Vertrag 11.4.7
    sonst: 'Keine Hörprobe',
    grund: {
      unplausibel: 'Keine Hörprobe: Datei wirkt beschädigt',
      kodieren_fehlgeschlagen: 'Keine Hörprobe: Datei wirkt beschädigt',
      zu_lang: 'Keine Hörprobe: zu lang',
      zeitgrenze: 'Keine Hörprobe: Umwandeln dauerte zu lange',
      kein_speicher: 'Keine Hörprobe: kein Platz',
      medien_nicht_erreichbar: 'Keine Hörprobe: NAS nicht erreichbar',
      ffmpeg_fehlt: 'Keine Hörprobe: Umwandler fehlt',
    },
  },
  boxkopie: { // Schneller Start (Design 8): eine Zeile unter einer langen Einzeldatei oder einer Ordner-Folge mit großen Tracks (Start mit Polster 6.1), nur mit der Fähigkeit `boxkopie`; „nicht vorbereitet“ nur für Administratoren. Gründe: Vertrag 14.2
    fertig: 'Für die Boxen vorbereitet ({stuecke}, {mb} MB).',
    stuecke: { eins: '1 Stück', mehr: '{anzahl} Stücke' },
    wartet: 'Wird für die Boxen vorbereitet.',
    wartet_auf_lautheit: 'Wartet auf die Lautstärke-Messung.',
    ohne_lautheit: 'Ohne Lautstärke-Messung vorbereitet.',
    fehler: 'Für die Boxen nicht vorbereitet: {grund}.',
    fehler_sonst: 'Für die Boxen nicht vorbereitet.',
    grund: {
      unplausibel: 'Datei wirkt beschädigt',
      kodieren_fehlgeschlagen: 'Datei wirkt beschädigt',
      zu_lang: 'zu lang',
      zeitgrenze: 'Umwandeln dauerte zu lange',
      kein_speicher: 'kein Platz',
      kontingent: 'der Platz für Box-Kopien ist voll',
      medien_nicht_erreichbar: 'NAS nicht erreichbar',
      ffmpeg_fehlt: 'Umwandler fehlt',
      kein_mp3: 'keine echte mp3-Datei, darum keine Box-Kopie',
      vbr_ohne_lame: 'ffmpeg ohne libmp3lame kann diese Datei nicht umwandeln',
      name_zu_lang: 'Name der Folge zu lang',
      original_aendert_sich: 'die Datei ändert sich laufend',
    },
  },
  reihenfolge: { fertig: 'Fertig mit Reihenfolge', hoch: '{titel} nach oben', runter: '{titel} nach unten' }, // Prototyp
  name: { titel: 'Umbenennen', label: 'Name', leer: 'Bitte einen Namen eingeben.', speichern: 'Speichern', gespeichert: 'Gespeichert.' }, // Prototyp
  art: { // Prototyp (Blatt „Was ist das?“)
    titel: 'Was ist das?',
    label: 'Art',
    gespeichert: 'Gespeichert: {art}.',
  },
  wahl: { // Ziel wählen (Verschieben, Zusammenführen)
    verschieben: 'Wohin verschieben?', // Prototyp
    zusammen: 'Mit welchem zusammenführen?', // Prototyp
    suchen: 'Suchen', // Beschriftung des Suchfelds (nur für Screenreader)
    platzhalter: 'Hörspiel, Buch oder Album suchen', // neu, nicht im Design
    wahlname: '{name} wählen', // aria-label der Zeilen
    nichts: 'Nichts gefunden.', // neu, nicht im Design
  },
  verschieben: { // Design 5.3 und Vertrag 26 („offener Punkt 3“: die Zeiger beginnen von vorn)
    titel: '„{titel}“ nach „{ziel}“ verschieben?',
    satz: 'Die Folge steht danach dort und nicht mehr hier.',
    tobies: { eins: '{anzahl} Tobie spielt genau diese Folge: {namen}. Er spielt sie danach weiter, beginnt aber auf der Box von vorn.', mehr: '{anzahl} Tobies spielen genau diese Folge: {namen}. Sie spielen sie danach weiter, beginnen aber auf der Box von vorn.' },
    knopf: 'Verschieben',
    fertig: '„{titel}“ ist jetzt in „{ziel}“.',
  },
  zusammen: { // Design 5.3 (Administratoren), Vertrag 27
    titel: '„{name}“ mit „{ziel}“ zusammenführen?',
    satz: 'Alle Folgen von „{name}“ kommen nach „{ziel}“. „{name}“ geht danach in den Papierkorb.',
    tobies: { eins: '{anzahl} Tobie spielt „{name}“: {namen}. Er spielt danach „{ziel}“ und beginnt auf der Box von vorn.', mehr: '{anzahl} Tobies spielen „{name}“: {namen}. Sie spielen danach „{ziel}“ und beginnen auf der Box von vorn.' },
    knopf: 'Zusammenführen',
    fertig: '„{name}“ ist jetzt in „{ziel}“ zusammengeführt.',
  },
  papierkorb: { // Design 5.3 und 10.3 (die Rückfrage nennt die Tobies mit Namen)
    titel: '„{titel}“ in den Papierkorb?',
    serie: 'Es verschwindet aus der Bibliothek.',
    folge: 'Es verschwindet aus der Liste.',
    tobies: { eins: '{anzahl} Tobie spielt dann nichts mehr: {namen}.', mehr: '{anzahl} Tobies spielen dann nichts mehr: {namen}.' },
    admin: 'Der Administrator sieht es und kann es zurückholen.', // AC3: statt „bekommt eine Mitteilung“
    knopf: 'In den Papierkorb',
    fertig: '„{titel}“ ist im Papierkorb.',
  },
  abbrechen: 'Abbrechen',
  schliessen: 'Schließen',
  mehr_laden: 'Mehr laden ({anzahl} weitere)', // Prototyp
};

// Cover ändern (Design 5.5; Paket A8f). Platzhalter: name.
export const COVER = {
  titel: 'Cover für „{name}“', // Design 5.5
  foto_waehlen: 'Foto wählen', // Design 5.5
  anderes_foto: 'Anderes Foto wählen', // neu, nicht im Design
  vorschau: 'Vorschau des Covers. Mit den Pfeiltasten verschiebst du das Foto.', // neu, nicht im Design
  pfeile: 'Foto verschieben', // neu, nicht im Design
  pfeil: { hoch: 'Foto nach oben', runter: 'Foto nach unten', links: 'Foto nach links', rechts: 'Foto nach rechts' }, // neu, nicht im Design
  regler: 'Ausschnitt größer oder kleiner', // Design 5.5
  groesser: 'größer', // neu, nicht im Design
  kleiner: 'kleiner', // neu, nicht im Design
  speichern: 'Speichern', // Design 5.5
  gespeichert: 'Das neue Cover ist gespeichert.', // neu, nicht im Design
  zurueck: 'Zurück zum automatischen Cover', // Design 5.5
  zurueck_fertig: 'Es gilt wieder das automatische Cover.', // neu, nicht im Design
  laedt: 'Das Foto wird geladen …', // neu, nicht im Design
  speichert: 'Wird gespeichert …', // neu, nicht im Design
  zurueck_laeuft: 'Einen Moment …', // neu, nicht im Design
  zu_gross: 'Das Foto ist zu groß (mehr als 20 MB). Nimm ein kleineres.', // Design 5.5
  kein_bild: 'Das ist kein Bild. Bitte ein Foto wählen.', // Design 5.5
  bild_zu_gross: 'Das Bild ist zu groß. Nimm ein anderes Foto.', // neu, nicht im Design (Backend `datei_zu_gross` beim Cover: der Text für Dateien mit 2 GB passt hier nicht)
  nach_verkleinern_zu_gross: 'Das Foto ist auch verkleinert noch zu groß. Nimm ein anderes Foto.', // neu, nicht im Design
  netz: 'Das Foto ist nicht angekommen. Prüfe die Verbindung und versuche es noch einmal.', // neu, nicht im Design
};

// Player und Reinhören (Design 5.12, 5.3, 5.2; Pakete A8b, A8e, A7c). Wörtlich aus dem Prototyp (docs/egm/ha-ui/prototyp.html) und Design 5.12.
// Platzhalter: titel, serie, name, zeit, eintrag.
/* Kapitel (A8d; Design 5.3, 5.12, 11.4.8; AM12, AM16: keine erklärenden Sätze). */
export const KAPITEL = {
  abschnitt: 'Kapitel', // Überschrift auf der Serienseite (Hörbuch aus einer Folge) und Titel des Blatts im Player
  nummer: 'Kapitel {nr}', // Titel, der nur aus einer Zahl besteht, und Rückfall ohne Titel
  nummer_titel: 'Kapitel {nr}: {titel}', // Zeile im Player
  ab: 'ab {start} · {laenge}', // „ab 2:49 · 0:19“ (Start und Länge)
  ab_start: 'ab {start}', // letzte Zeile ohne bekannte Länge
  gehoert: 'gehört', hier_weiter: 'hier weiter', laeuft: 'läuft', // Zustandswörter (Farbe nie allein)
  aria: 'Kapitel {nr}: {titel}, ab {start}', // Zeile als Knopf
  aria_eigen: '{titel}, ab {start}', // der Titel beginnt selbst mit „Kapitel“ (AM22): kein zweites „Kapitel {nr}:“
  aria_aktuell: ', aktuelles Kapitel',
  aria_abspielen: ', abspielen',
  aria_oeffnen: ', Player öffnen',
  schliessen: 'Schließen',
};

export const PLAYER = {
  mini: {
    oeffnen: 'Player öffnen: {titel}, {serie}', // aria-label der Leiste
    tipp: 'Antippen oder nach oben wischen: Player öffnen', // title der Leiste (Prototyp)
    abspielen: 'Abspielen',
    pause: 'Pause',
  },
  voll: {
    laeuft: 'Läuft gerade',
    gesperrt: 'Gesperrt', // Titel der Ansicht, solange gesperrt (Design 5.12, X14)
    schliessen: 'Player schließen',
    mehr: 'Mehr zum Player',
    position: 'Position in der Folge',
    vorige: 'Vorige Folge',
    naechste: 'Nächste Folge',
    zurueck30: '30 Sekunden zurück',
    vor30: '30 Sekunden vor',
    sperren: 'Sperren',
    entsperren_aria: 'Entsperren: 2 Sekunden gedrückt halten',
    gedrueckt_halten: 'Gedrückt halten',
    entsperren_hinweis: 'Zum Entsperren zwei Sekunden gedrückt halten.', // Meldung beim kurzen Tippen
    ansage_gesperrt: 'Gesperrt. Zum Entsperren zwei Sekunden gedrückt halten.',
    ansage_entsperrt: 'Entsperrt.',
    folge_von: '{eintrag} · {nr} von {anzahl}', // „Eintrag · 2 von 20“
    zeit_von: '{zeit} von {gesamt}', // aria-valuetext der Zeitleiste
    vorbereitet: 'Die Hörprobe wird vorbereitet …', // Anzeige in der Vollansicht und Karte der Serienseite, Satz in HOERPROBE.vorbereitung
    kapitel: 'Kapitel', // Knopf neben „Sperren“ (A8d, Design 5.12)
    kapitel_zeile: '{titel} ({nr} von {anzahl})', // Zeile unter dem Titel: „Kapitel 8: Das Echo (8 von 12)“
  },
  tempo: { titel: 'Wiedergabe', abschnitt: 'Geschwindigkeit', label: 'Geschwindigkeit', werte: { 1: '1×', 1.25: '1,25×', 1.5: '1,5×' }, schliessen: 'Schließen' }, // Design 5.12, X14
  knopf: { // „Reinhören“ auf der Serienseite (Design 5.3)
    rein: 'Reinhören',
    weiter: 'Hier weiterhören',
    nochmal: 'Noch einmal hören',
    pause: 'Pause',
    zusatz: '{ziel} · ab {zeit}', // „Folge 3: Die alte Mühle · ab 0:47“
    laeuft: '{ziel} · läuft', // AM15: dieselbe Zeile beim Abspielen
  },
  folge: { abspielen: '{titel} abspielen', pausieren: '{titel} pausieren', oeffnen: '{titel} im Player öffnen' }, // aria-label der Abspielknöpfe der Zeilen; `oeffnen` (AM13) für die geladene Folge der Serienseite
  reihe: { weiterhoeren: '{name} weiterhören' }, // aria-label des Knopfs auf der Kachel der Reihe „Am Handy weiterhören“ (Start)
  anzeige: { laeuft: 'läuft gerade', pausiert: 'pausiert' }, // Abspiel-Anzeige (drei Balken), Design 4
};

// Altersfilter (Design altersfilter.md, 5.1 bis 5.5). Platzhalter: alter, anzahl.
export const ALTER = {
  jahre: { eins: '{anzahl} Jahr', mehr: '{anzahl} Jahre' }, // aria-label der Knöpfe
  null_jahre: '0 Jahre, für alle', // aria-label des Knopfs 0
  ab: 'ab {alter}', // Anzeige im Kopf der Serienseite
  titel: 'Ab welchem Alter?', // Blatt „Alter festlegen“
  menue: 'Alter festlegen',
  label: 'Alter', // Name der Wahl im Blatt
  loeschen: 'Wert von Hand löschen',
  danach: 'Dann gilt wieder: ab {alter}',
  danach_keins: 'Dann gibt es keine Altersangabe',
  gespeichert: 'Alter gespeichert: ab {alter}',
  entfernt: 'Alter entfernt',
};

// Auswahl je Box (Design auswahl-je-box.md, 6). Platzhalter: titel, grund, box, anzahl, gb, alter, n.
export const AUSWAHL = {
  haekchen: {
    menue: 'Auf die Boxen', // Punkt im Menü der Serie (Häkchen), Fähigkeit `auswahl`
    gesetzt: '„{titel}“ kommt auf die Boxen.',
    genommen: '„{titel}“ hat kein Häkchen mehr.',
    liste: 'Auf die Boxen: {titel}', // Häkchen in der Listenansicht der Bibliothek (B-076), Name für Screenreader
  },
  grund: { tobie: 'wegen eines Tobies', haekchen: 'mit Häkchen', alter: 'wegen des Alters', neu: 'weil neu' },
  zeile: 'Auf den Boxen: {grund}', // Kopf der Serienseite und Zusatz im Menü, wenn der Eintrag aus einem Grund auf den Boxen ist
  zeile_folge: 'Auf den Boxen: nur Folge, {grund}',
  plakette: { tobie: 'Auf Box: Tobie', haekchen: 'Auf Box: Häkchen', alter: 'Auf Box: Alter', neu: 'Auf Box: neu' }, // Bibliothek, Filter „Auf den Boxen“
  plakette_folge: '{text} · nur Folge',
  titel: 'Auf den Boxen', // Abschnitt auf „Geräte“
  summe: 'Auswahl: {anzahl} Einträge, {gb} GB',
  summe_eins: 'Auswahl: 1 Eintrag, {gb} GB',
  summe_leer: 'Noch keine Auswahl berechnet.',
  summe_keine: 'Keine Einträge in der Auswahl', // die Rechnung ergab nichts (HA meldet 0 Einträge; veröffentlicht wird dann nichts)
  gekuerzt: 'Auswahl gekürzt: Nicht alle Einträge passen in die Nachricht an die Boxen. Bitte {verwalter_dat} Bescheid sagen.',
  box_uebernimmt: '{box}: übernimmt die neue Auswahl', // Box meldet eine ältere Revision (B7, 02.12.)
  box_sync: '{box}: Sync läuft, {prozent} %',
  box_sync_ohne: '{box}: Sync läuft', // ohne `status.sync.prozent`
  box_alles: '{box}: alles auf der Box',
  box_wartet: '{box}: wartet auf Bestätigung', // NP-3 (Runde 6, 02.12.): die Box wartet mit dem Löschen
  box_abgebrochen: '{box}: letzter Sync abgebrochen', // NP-3: `sync.zustand` = `fehler` oder `sync.ergebnis` = `abgebrochen`
  box_abgelehnt: '{box}: hat die Auswahl abgelehnt', // NP-1: Kurzform bei `revision_zu_niedrig`; bei `liste_id_fremd` gilt `warnung.abgelehnt_fremd`
  box_fehlt: { eins: '{box}: es fehlen {gb} GB, {anzahl} Eintrag weggelassen', mehr: '{box}: es fehlen {gb} GB, {anzahl} Einträge weggelassen' },
  box_ohne: '{box}: meldet noch keine Auswahl',
  gesperrt: {
    titel: 'Auswahl gesperrt',
    text: 'Home Assistant hat seine Datei mit der Auswahl verloren. Es wird nichts mehr berechnet und nichts an die Boxen geschickt. Die Boxen behalten ihren Stand.',
    admin: 'Zum Aufheben wähle unten die Altersgrenze (auch „Aus“ ist eine Wahl). Als „neu“ gilt dann, was in den letzten 30 Tagen dazukam.',
    nicht_admin: 'Bitte {verwalter_dat} Bescheid sagen.',
    wahl: 'Bitte wählen',
    frage: 'Sperre aufheben?',
    frage_wert: 'Altersgrenze: {wert}. Damit hebst du die Sperre auf.',
    frage_text: 'Home Assistant rechnet die Auswahl neu und schickt sie an die Boxen. Als „neu“ gilt, was in den letzten 30 Tagen dazukam.',
    aufgehoben: 'Die Sperre ist aufgehoben.',
  },
  alter: {
    label: 'Altersgrenze',
    hilfe: 'Einträge bis zu diesem Alter kommen auf die Boxen. Einträge ohne Altersangabe zählen dabei nicht.',
    aus: 'Aus',
    jahre: { eins: '{anzahl} Jahr', mehr: '{anzahl} Jahre' },
    gespeichert: 'Altersgrenze gespeichert.',
    aus_gespeichert: 'Altersgrenze ausgeschaltet.',
    frage: 'Das nimmt Einträge von den Boxen',
    entfaellt: 'Das nimmt {anzahl} Einträge ({gb} GB) von den Boxen.',
    entfaellt_eins: 'Das nimmt 1 Eintrag ({gb} GB) von den Boxen.',
    speichern: 'Trotzdem speichern',
    speichern_sperre: 'Sperre aufheben',
    abbrechen: 'Abbrechen',
  },
  warnung: {
    label: 'Hinweise zur Auswahl',
    weggelassen: { eins: 'Auf {box} ist nicht genug Platz: {anzahl} Eintrag fehlt.', mehr: 'Auf {box} ist nicht genug Platz: {anzahl} Einträge fehlen.' },
    weggelassen_link: 'Weggelassene ansehen',
    abgelehnt_fremd: 'Auswahl wartet auf passende Konfiguration.',
    abgelehnt_zeit: '{box} hat die Auswahl abgelehnt: Ihr Stand wirkt neuer. Uhr von Home Assistant prüfen. Wenn es so bleibt, sag {verwalter_dat} Bescheid.',
    wartet: 'Box wartet auf Bestätigung',
    wartet_text: '{box} will {gb} GB ({anzahl} Einträge) löschen.',
    wartet_text_eins: '{box} will {gb} GB (1 Eintrag) löschen.',
    wartet_text_rsync: '{box} will viele Dateien löschen ({gb} GB).', // Grund `rsync`: `anzahl` zählt dort keine Einträge
    wartet_nur_admin: 'Das kann nur ein Administrator bestätigen.',
    bestaetigen: 'Bestätigen',
    uhr: 'Uhr der Box unsicher',
    bestaetigt: 'Bestätigt. Die Box löscht jetzt.',
    bestaetigt_knopf: 'Bestätigt, die Box löscht gleich',
    nichts_wartet: 'Die Box wartet auf nichts mehr. Die Ansicht ist neu geladen.',
    stand_veraltet: 'Die Auswahl hat sich inzwischen geändert. Die Ansicht ist neu geladen. Prüfe noch einmal, was gelöscht werden soll.',
  },
};

// Stern und Favoriten (Stufe B, Design 7): Knopf im Kopf der Serienseite, Punkt „⋯“ der Folge, kleiner Stern in Zeilen und Kacheln.
export const STERN = {
  klein: 'Favorit', // aria-label des kleinen Sterns in Zeilen und Kacheln
  knopf: 'Favorit: {titel}', // aria-label des Knopfs im Kopf der Serienseite (mit `aria-pressed`); das Wort „Favorit“ steht im Namen
  sichtbar: 'Favorit', // Text neben dem Stern am Computer
  menue_an: 'Zu Favoriten',
  menue_aus: 'Aus Favoriten',
  gesetzt: '„{titel}“ ist jetzt ein Favorit.',
  genommen: '„{titel}“ ist kein Favorit mehr.',
};

// Unterseite „Gehört“ (Stufe B, Design 7 und 5.10). Für Eltern überall gleich: „Hörzeit“, „Mal“, „fertig“.
export const GEHOERT = {
  titel: 'Gehört',
  wer: 'Wer?',
  alle: 'Alle', alle_boxen: 'Alle Boxen',
  zeitraum: { label: 'Zeitraum', woche: 'Woche', monat: 'Monat', jahr: 'Jahr', alles: 'Alles' },
  leer_zeitraum: 'In diesem Zeitraum wurde nichts gehört.',
  rangliste: {
    titel: 'Wer hat was gehört?',
    spalten: { titel: 'Titel', hoerzeit: 'Hörzeit', mal: 'Mal', fertig: 'fertig' },
    zeile: '{name}: Hörzeit {hoerzeit}, {mal}, fertig {fertig}. Aufteilung nach Folgen ansehen.', // aria-label der Zeilen
    zeile_ohne_fertig: '{name}: Hörzeit {hoerzeit}, {mal}. Aufteilung nach Folgen ansehen.',
    mal: { eins: '1 Mal', mehr: '{anzahl} Mal' },
    fertig_von: '{fertig} von {gesamt}', // gesprochen: „17 von 20“
    mehr: 'Alle {anzahl} zeigen', weniger: 'Nur die ersten 10 zeigen',
    weitere: 'Es gibt noch mehr Einträge, als hier stehen.',
  },
  aufteilung: {
    titel: 'Aufteilung nach Folgen',
    zurueck: '‹ Rangliste',
    summe: 'Summe',
    spalten: { folge: 'Folge', hoerzeit: 'Hörzeit', mal: 'Mal', fertig: 'fertig' },
    fertig_mal: '{anzahl}×',
    nie: '–',
  },
  tag: {
    titel: { tag: 'Hörzeit pro Tag', woche: 'Hörzeit pro Woche', monat: 'Hörzeit pro Monat' },
    satz: {
      woche: 'In den letzten 7 Tagen: {summe}', monat: 'In den letzten 30 Tagen: {summe}', jahr: 'Im letzten Jahr: {summe}', alles: 'Insgesamt: {summe}',
      von_bis: 'Vom {von} bis zum {bis}: {summe}',
    },
    aufteilung: '({teile})',
    achse: 'Minuten',
    bild: 'Säulendiagramm „{titel}“. {satz}',
    keine: '0 Min.',
    spalten: { tag: 'Tag', woche: 'Woche', monat: 'Monat', hoerzeit: 'Hörzeit', summe: 'Summe', davon: 'Davon' },
    woche_kurz: 'KW {nr}',
  },
  stunde: {
    titel: 'Tageszeiten',
    satz: 'Am meisten um {stunde} Uhr.',
    satz_keine: 'In diesem Zeitraum wurde nichts gehört.',
    achse: 'Minuten',
    bild: 'Säulendiagramm „Tageszeiten“. {satz}',
    spalten: { stunde: 'Uhrzeit', hoerzeit: 'Hörzeit' },
    uhr: '{stunde} Uhr',
  },
  tabelle: 'Zahlen als Tabelle',
  gezaehlt: {
    titel: 'Was wird gezählt?',
    zeilen: [
      { k: 'Hörzeit', t: 'Gezählt wird, was wirklich gespielt wurde, nach der Länge des Inhalts. Schneller abspielen macht die Hörzeit nicht länger, Zurückspringen zählt nicht doppelt.' },
      { k: 'Pausen', t: 'Pausen bis 30 Minuten gehören zum selben Hören.' },
      { k: 'Mal', t: 'Eine Folge, die mit Pausen bis 30 Minuten dazwischen gehört wird, ist ein Mal. Es zählt ab 10 Sekunden. Wer sie nach dem Ende noch einmal hört, hat ein neues Mal.' },
      { k: 'fertig', t: 'Eine Folge ist fertig, wenn sie bis zum Ende gehört wurde und dabei mindestens 80 Prozent ihrer Länge zusammengekommen sind. Ein Hörbuch, das in Portionen über mehrere Tage gehört wird, zählt auch.' },
      { k: 'Reinhören', t: 'Boxen und Reinhören am Handy oder Computer zählen gleich. Zwei Fenster mit derselben Folge zählen doppelt.' },
    ],
  },
  einheit: { std: 'Std.', min: 'Min.', sek: 'Sek.' },
};

// Online-Suche (Design docs/designs/online-suche.md Abschnitt 10, Paket OS4). Quellen heißen „Apple“ und „Tonies“ (R5), Namensvorschläge „Claude“.
// Die Seite erklärt sich selbst (erklaersaetze.md): nur Zustände, Folgen und Rückmeldungen.
export const ONLINE = {
  quelle: { itunes: 'Apple', tonies: 'Tonies', claude: 'Claude', tonies_shop: 'Tonies-Shop' },
  feld: { serie_name: 'Name', folge_titel: 'Folge', nummer: 'Nummer', art: 'Art', cover: 'Cover', beschreibung: 'Beschreibung', alter_ab: 'Alter' },
  und: ' und ', // „Cover und Art“, „Cover, Art und Nummer“
  hinweis: { // Zeile im Kopf der Serienseite (R1: für alle)
    zeile: 'Aus der Online-Suche übernommen: {felder}.',
    zurueck: 'Zurücknehmen',
    frag: 'Frag einen Administrator, wenn etwas nicht stimmt.',
  },
  menue: { suchen: 'Online suchen', cover_weg: 'Online-Cover entfernen', cover_weg_fertig: 'Das Online-Cover ist entfernt.' },
  suche: { // Blatt „Online suchen“
    titel: 'Online suchen',
    label: 'Suchtext',
    knopf: 'Suchen',
    laeuft: 'Suche bei Apple und Tonies …',
    nichts: 'Nichts gefunden. Versuch einen anderen Namen.',
    keine_quelle: 'Online-Suche gerade nicht erreichbar, später noch einmal.',
    quelle_aus: '{quelle} antwortet gerade nicht. Das sind nur Treffer von {andere}.',
    quelle_pause: '{quelle} braucht eine Pause. Das sind nur Treffer von {andere}.',
    quelle_aus_allein: '{quelle} antwortet gerade nicht.', // die andere Quelle antwortet auch nicht: kein „nur Treffer von …“
    quelle_pause_allein: '{quelle} braucht eine Pause.',
    zu_kurz: 'Gib mindestens 2 Zeichen ein.',
    quelle_pause_bis: '{quelle} braucht eine Pause, bis {uhr_bis}.',
    nur_treffer: 'Das sind nur Treffer von {andere}.',
    abgelaufen: 'Die Suche ist zu alt. Such bitte noch einmal.',
    treffer: 'Treffer',
    frueher: 'früher abgelehnt',
    ohne_cover: 'ohne Bild',
    nummer: 'Folge {nr}',
    tracks: { eins: '{anzahl} Titel', mehr: '{anzahl} Titel' },
    vorschau: 'Vorschaubild: {titel}',
    waehlen: '{titel} ansehen',
    schliessen: 'Schließen',
  },
  uebersicht: { // Übersicht „heute → neu“
    titel: 'Was soll übernommen werden?',
    zurueck: 'Zurück',
    uebernehmen: 'Übernehmen',
    alles_gleich: 'Hier ist schon alles so.',
    hand: 'von Hand gesetzt oder zurückgenommen', // B-079: `hand` im Vertrag heißt „nicht automatisch ändern“, das gilt auch nach „Zurücknehmen“
    heute: 'heute',
    neu: 'neu',
    leer: 'leer',
    mehr: 'mehr',
    weniger: 'weniger',
    alter: 'ab {alter}',
    folge_von: 'Folge „{folge}“',
    cover_heute: 'Cover heute',
    cover_neu: 'neues Cover',
    cover_ohne: 'ohne Bild',
    cover_ohne_bild: 'Neues Cover: Das Bild siehst du erst bei „Online suchen“.',
    cover_vorschau_weg: 'Das Bild ist nicht mehr da. Öffne den Vorschlag noch einmal.',
    aus: '{feld} übernehmen',
    grund: 'Grund von Claude: {grund}',
    fertig: 'Übernommen.',
    fertig_name: 'Der Name ist geändert.',
  },
  vorschlag: { // Karte „bitte ansehen“ (nur Administratoren)
    titel: 'Vorschlag aus der Online-Suche',
    karte: 'Vorschläge der Online-Suche',
    von: 'Vorschlag aus der Online-Suche: {felder} von {quelle}',
    name: 'Vorschlag von Claude: Name „{name}“',
    zusammen: 'Vorschlag von Claude: mit „{ziel}“ zusammenführen',
    zusammen_ohne_name: 'Vorschlag von Claude: mit einem anderen Eintrag zusammenführen',
    ansehen: 'Ansehen',
    uebernehmen: 'Übernehmen',
    zusammenfuehren: 'Zusammenführen …',
    nein: 'Nein',
    verworfen: 'Der Vorschlag ist verworfen.',
    aria_ansehen: 'Vorschlag ansehen: {text}',
    aria_nein: 'Vorschlag ablehnen: {text}',
    aria_uebernehmen: 'Vorschlag übernehmen: {text}',
  },
  zuruecknehmen: { // Blatt „Zurücknehmen?“ (GR-14)
    titel: 'Zurücknehmen?',
    text: 'Alle Änderungen der Online-Suche an diesem Eintrag nehmen wir zurück. Zuletzt: {felder}.',
    knopf: 'Zurücknehmen',
    fertig: 'Zurückgenommen.',
    uebersprungen: { eins: 'Zurückgenommen. 1 Feld blieb, weil es inzwischen geändert wurde.', mehr: 'Zurückgenommen. {anzahl} Felder blieben, weil sie inzwischen geändert wurden.' },
  },
  folge: { // Folgenzeile (alle Benutzer, R4)
    alter: 'ab {alter}',
    alter_aria: 'Empfohlen ab {alter} Jahren',
    beschreibung: 'Beschreibung',
    beschreibung_zu: 'Beschreibung ausblenden',
    beschreibung_aria: 'Beschreibung von {titel} zeigen',
    beschreibung_zu_aria: 'Beschreibung von {titel} ausblenden',
    laedt: 'Beschreibung wird geladen …',
    quelle: { tonies_shop: 'Von Tonies', itunes: 'Von Apple' },
  },
  technik: { // Technik › Online-Suche
    titel: 'Online-Suche', zeile: 'Cover und Angaben aus dem Netz, Lauf über die Bibliothek', // Zeile in der Liste der Technik (Muster X10), nur mit Fähigkeit `online_suche`
    quellen: 'Quellen',
    lauf: 'Lauf',
    letzte: 'Letzte Läufe',
    quelle_ok: 'erreichbar',
    quelle_aus: 'antwortet gerade nicht',
    quelle_pause: 'Pause bis {uhr_bis}',
    claude_aus: 'nicht eingerichtet, keine Namensvorschläge',
    claude_ok: 'bereit',
    claude_nein: 'antwortet gerade nicht',
    liste: 'Tonie-Liste',
    liste_stand: 'Stand {stand}, {anzahl}',
    liste_eintraege: { eins: '1 Eintrag', mehr: '{anzahl} Einträge' },
    liste_keine: 'noch nicht geladen',
    starten: 'Bibliothek durchsuchen',
    anhalten: 'Anhalten',
    gestartet: 'Der Lauf ist gestartet.',
    kein_lauf: 'Kein Lauf.',
    laeuft: 'Läuft: {erledigt} von {gesamt}.',
    zahlen: '{geaendert} geändert, {vorschlaege} Vorschläge, {keiner} ohne Treffer.',
    pause: 'Pause bis {uhr_bis}, weil {quelle} bremst.',
    pause_ohne: 'Pause bis {uhr_bis}.',
    wird_angehalten: 'Hält nach dieser Serie an.',
    fertig: 'Fertig: {geaendert} Einträge geändert, {vorschlaege} Vorschläge, {keiner} ohne Treffer.',
    angehalten: 'Angehalten.',
    abgebrochen: 'Abgebrochen. Du kannst neu starten.',
    abgebrochen_grund: { neustart: 'Abgebrochen (Neustart). Du kannst neu starten.', quelle: 'Abgebrochen: Quelle nicht erreichbar.', angehalten: 'Angehalten.' },
    fortschritt: 'Fortschritt der Suche',
    alle_zurueck: 'Alle zurücknehmen',
    alle_zurueck_aria: 'Alle Änderungen des Laufs von {zeit} zurücknehmen',
    alle_zurueck_titel: 'Alle zurücknehmen?',
    alle_zurueck_text: { eins: '1 Eintrag geht auf die alten Werte zurück.', mehr: '{anzahl} Einträge gehen auf die alten Werte zurück.' },
    rueck_laeuft: 'Wird zurückgenommen: {erledigt} von {gesamt}.',
    keine_laeufe: 'Noch kein Lauf.',
    lauf_vom: 'Lauf vom {zeit}',
    aenderungen: 'Liste der Änderungen', // je Lauf, aufklappbar (T11, nur mit Fähigkeit `online_lauf_liste`)
    aenderungen_aria: 'Liste der Änderungen des Laufs von {zeit}',
    liste_laedt: 'Die Liste wird geladen …',
    liste_leer: 'In dieser Liste steht nichts mehr.',
    liste_weitere: 'Es gibt mehr als {max} Änderungen; hier stehen die ersten {max}, nach Namen sortiert. Mit „Alle zurücknehmen“ gehen alle zurück.',
    liste_status: { fertig: 'Geändert', zurueckgenommen: 'Zurückgenommen' },
    eintrag_zurueck: 'Zurücknehmen',
    eintrag_zurueck_aria: '{name}: {felder} zurücknehmen',
  },
};
