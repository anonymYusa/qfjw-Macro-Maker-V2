# -*- coding: utf-8 -*-
"""
qfjw's Macro Maker V2
=====================
Controller (PlayStation / Xbox) -> configurable edit / select macro sequence
(keyboard / mouse via Windows SendInput).

Requirements:  pip install customtkinter pygame-ce
Platform:      Windows 10/11
"""
from __future__ import annotations

import os
import sys
import json
import time
import queue
import ctypes
import threading
from collections import deque
from ctypes import wintypes
from dataclasses import dataclass, asdict, fields
from datetime import datetime
from pathlib import Path

if sys.platform != "win32":
    sys.exit("This tool uses the Windows API (SendInput) and only runs on Windows.")

# --- SDL hints MUST be set before importing pygame ---------------------------
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
os.environ.setdefault("SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS", "1")
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import tkinter as tk
from tkinter import filedialog, messagebox
import customtkinter as ctk
import pygame
from pygame._sdl2 import controller as sdl_controller

# =============================================================================
#  Constants / design
# =============================================================================
APP_NAME = "qfjw's Macro Maker V2"

if getattr(sys, "frozen", False):
    APP_DIR = Path(os.environ.get("APPDATA", str(Path.home()))) / "qfjw_Macro_Maker_V2"
else:
    APP_DIR = Path(__file__).resolve().parent
try:
    APP_DIR.mkdir(parents=True, exist_ok=True)
except OSError:
    pass
PROFILE_DIR = APP_DIR / "profiles"
SETTINGS_FILE = APP_DIR / "settings.json"

BG = "#0E0817"
SURFACE = "#150E24"
CARD = "#1A1230"
CARD_BORDER = "#2F2152"
FIELD = "#241A3F"
FIELD_HOVER = "#2F2252"
ACCENT = "#8A2BE2"
ACCENT_LIGHT = "#B266FF"
ACCENT_SOFT = "#D4A8FF"
TEXT = "#EFE9FA"
MUTED = "#9488B0"
GREEN = "#00E676"
RED = "#FF1744"
AMBER = "#FFC107"
MAGENTA = "#E040FB"

SEQUENCE_MODES = ("separate", "combined", "hold_edit")

# =============================================================================
#  Translations  (order: en, de, it, es, fr, ru)
# =============================================================================
LANGS = [("en", "English"), ("de", "Deutsch"), ("it", "Italiano"),
         ("es", "Español"), ("fr", "Français"), ("ru", "Русский")]
LANG_IDX = {code: i for i, (code, _n) in enumerate(LANGS)}
_CUR = {"lang": "en"}

STRINGS = {
    "subtitle": (
        "Controller  →  Keyboard / Mouse macro sequence",
        "Controller  →  Tastatur / Maus Makro-Sequenz",
        "Controller  →  Sequenza macro tastiera / mouse",
        "Mando  →  Secuencia de macro de teclado / ratón",
        "Manette  →  Séquence de macros clavier / souris",
        "Контроллер  →  Макрос клавиатуры / мыши"),
    "w_welcome": ("WELCOME", "WILLKOMMEN", "BENVENUTO", "BIENVENIDO", "BIENVENUE",
                  "ДОБРО ПОЖАЛОВАТЬ"),
    "w_lang": ("1 · Choose your language", "1 · Sprache wählen", "1 · Scegli la lingua",
               "1 · Elige tu idioma", "1 · Choisissez votre langue", "1 · Выберите язык"),
    "w_ctrl": ("2 · Choose your controller", "2 · Controller wählen",
               "2 · Scegli il controller", "2 · Elige tu mando",
               "2 · Choisissez votre manette", "2 · Выберите контроллер"),
    "w_start": ("START", "STARTEN", "AVVIA", "INICIAR", "DÉMARRER", "СТАРТ"),
    "w_apply": ("APPLY", "ÜBERNEHMEN", "APPLICA", "APLICAR", "APPLIQUER", "ПРИМЕНИТЬ"),
    "w_later": (
        "You can change language and controller later with the ⚙ Setup button.",
        "Sprache und Controller kannst du später über den Button ⚙ Setup ändern.",
        "Puoi cambiare lingua e controller in seguito con il pulsante ⚙ Setup.",
        "Puedes cambiar el idioma y el mando más tarde con el botón ⚙ Setup.",
        "Vous pouvez modifier la langue et la manette plus tard avec le bouton ⚙ Setup.",
        "Язык и контроллер можно изменить позже кнопкой ⚙ Setup."),
    "w_disclaimer": (
        "Notice: Many online games (e.g. with Easy Anti-Cheat or BattlEye) forbid macros or "
        "simulated inputs. Use this tool at your own risk and read your game's rules first.",
        "Hinweis: Viele Online-Spiele (z. B. mit Easy Anti-Cheat oder BattlEye) verbieten Makros "
        "bzw. simulierte Eingaben. Nutzung auf eigenes Risiko - lies vorher die Regeln deines Spiels.",
        "Avviso: molti giochi online (ad es. con Easy Anti-Cheat o BattlEye) vietano macro o input "
        "simulati. Usa questo strumento a tuo rischio e leggi prima le regole del gioco.",
        "Aviso: muchos juegos online (p. ej. con Easy Anti-Cheat o BattlEye) prohíben las macros o "
        "las entradas simuladas. Úsalo bajo tu responsabilidad y lee antes las normas del juego.",
        "Avis : de nombreux jeux en ligne (p. ex. avec Easy Anti-Cheat ou BattlEye) interdisent les "
        "macros ou les entrées simulées. À vos risques et périls - lisez d'abord les règles du jeu.",
        "Внимание: во многих онлайн-играх (например, с Easy Anti-Cheat или BattlEye) макросы и "
        "эмуляция ввода запрещены. Используйте программу на свой риск и сначала изучите правила игры."),
    "no_controller": ("No controller connected", "Kein Controller verbunden",
                      "Nessun controller collegato", "Ningún mando conectado",
                      "Aucune manette connectée", "Контроллер не подключён"),
    "connected": ("Connected: {0}", "Verbunden: {0}", "Connesso: {0}", "Conectado: {0}",
                  "Connectée : {0}", "Подключено: {0}"),
    "macro_on": ("●  MACRO ACTIVE", "●  MAKRO AKTIV", "●  MACRO ATTIVA", "●  MACRO ACTIVA",
                 "●  MACRO ACTIVE", "●  МАКРОС ВКЛ"),
    "macro_off": ("○  MACRO OFF", "○  MAKRO AUS", "○  MACRO OFF", "○  MACRO APAGADA",
                  "○  MACRO INACTIVE", "○  МАКРОС ВЫКЛ"),
    "card_input": ("CONTROLLER INPUT", "CONTROLLER-EINGABE", "INPUT CONTROLLER",
                   "ENTRADA DEL MANDO", "ENTRÉE MANETTE", "ВВОД С КОНТРОЛЛЕРА"),
    "card_output": ("PC OUTPUT", "PC-AUSGABE", "OUTPUT PC", "SALIDA DEL PC", "SORTIE PC",
                    "ВЫВОД НА ПК"),
    "card_timing": ("TIMING", "TIMING", "TEMPISTICHE", "TIEMPOS", "TEMPORISATION", "ТАЙМИНГ"),
    "card_live": ("LIVE MONITOR", "LIVE-MONITOR", "MONITOR LIVE", "MONITOR EN VIVO",
                  "MONITEUR EN DIRECT", "МОНИТОР"),
    "card_log": ("LOG / TEST CONSOLE", "LOG / TEST-KONSOLE", "LOG / CONSOLE DI TEST",
                 "REGISTRO / CONSOLA DE PRUEBA", "JOURNAL / CONSOLE DE TEST",
                 "ЖУРНАЛ / ТЕСТ-КОНСОЛЬ"),
    "card_profile": ("PROFILE", "PROFIL", "PROFILO", "PERFIL", "PROFIL", "ПРОФИЛЬ"),
    "lbl_edit_trigger": ("Edit trigger", "Edit-Auslöser", "Trigger Edit", "Disparador Edit",
                         "Déclencheur Edit", "Кнопка Edit"),
    "lbl_drag_trigger": ("Select/Drag trigger", "Auswahl/Drag-Auslöser", "Trigger Selezione/Drag",
                         "Disparador Selección/Drag", "Déclencheur Sélection/Drag",
                         "Кнопка выбора/Drag"),
    "lbl_toggle": ("Toggle (optional)", "Toggle (optional)", "Toggle (opzionale)",
                   "Interruptor (opcional)", "Bascule (optionnel)", "Вкл/выкл (необяз.)"),
    "lbl_edit_key": ("Edit key", "Edit-Taste", "Tasto Edit", "Tecla Edit", "Touche Edit",
                     "Клавиша Edit"),
    "lbl_drag_key": ("Select/Drag key", "Auswahl/Drag-Taste", "Tasto Selezione/Drag",
                     "Tecla Selección/Drag", "Touche Sélection/Drag", "Клавиша выбора/Drag"),
    "lbl_drag_mode": ("Drag behavior", "Drag-Verhalten", "Comportamento drag",
                      "Comportamiento de drag", "Comportement du drag", "Режим Drag"),
    "lbl_sequence": ("Sequence", "Ablauf", "Sequenza", "Secuencia", "Séquence",
                     "Последовательность"),
    "lbl_hotkey": ("On/Off hotkey", "Ein/Aus-Hotkey", "Hotkey On/Off", "Atajo On/Off",
                   "Raccourci On/Off", "Горячая клавиша"),
    "btn_capture": ("Capture", "Erfassen", "Rileva", "Capturar", "Capturer", "Запись"),
    "btn_capture_kb": ("⌨ Capture", "⌨ Erfassen", "⌨ Rileva", "⌨ Capturar", "⌨ Capturer",
                       "⌨ Запись"),
    "btn_press_btn": ("Press button ...", "Drücke Taste ...", "Premi un tasto ...",
                      "Pulsa un botón ...", "Appuyez ...", "Нажмите ..."),
    "btn_press_key": ("Press key ...", "Taste drücken ...", "Premi un tasto ...",
                      "Pulsa una tecla ...", "Appuyez ...", "Нажмите ..."),
    "none": ("— none —", "— keine —", "— nessuno —", "— ninguno —", "— aucun —", "— нет —"),
    "mode_hold": ("Hold", "Halten", "Tieni", "Mantener", "Maintenir", "Удержание"),
    "mode_click": ("Click", "Klick", "Clic", "Clic", "Clic", "Клик"),
    "seq_separate": ("Separate", "Getrennt", "Separato", "Separado", "Séparé", "Раздельно"),
    "seq_combined": ("Combined", "Kombiniert", "Combinato", "Combinado", "Combiné", "Вместе"),
    "seq_hold_edit": ("Hold edit", "Edit halten", "Edit tenuto", "Mantener edit",
                      "Edit maintenu", "Edit удерж."),
    "scancode_switch": (
        "Send hardware scancodes (recommended for games)",
        "Hardware-Scancodes senden (empfohlen für Spiele)",
        "Invia scancode hardware (consigliato per i giochi)",
        "Enviar scancodes de hardware (recomendado para juegos)",
        "Envoyer des scancodes matériels (recommandé pour les jeux)",
        "Отправлять аппаратные скан-коды (рекомендуется для игр)"),
    "seq_hint": (
        "Hold edit: edit key stays held until you release the trigger\n"
        "(= 'Confirm edit on release'). Combined: edit is tapped.\n"
        "Separate: edit and select are independent.",
        "Edit halten: Edit-Taste bleibt gehalten, bis der Auslöser losgelassen wird\n"
        "(= 'Bearbeitung beim Loslassen bestätigen'). Kombiniert: Edit wird getippt.\n"
        "Getrennt: Edit und Auswahl sind unabhängig.",
        "Edit tenuto: il tasto Edit resta premuto finché rilasci il trigger\n"
        "(= 'Conferma modifica al rilascio'). Combinato: Edit viene toccato.\n"
        "Separato: Edit e selezione sono indipendenti.",
        "Mantener edit: la tecla Edit se mantiene hasta soltar el disparador\n"
        "(= 'Confirmar edición al soltar'). Combinado: Edit se pulsa una vez.\n"
        "Separado: Edit y selección son independientes.",
        "Edit maintenu : la touche Edit reste appuyée jusqu'au relâchement\n"
        "(= « Confirmer l'édition au relâchement »). Combiné : Edit est tapé.\n"
        "Séparé : Edit et sélection sont indépendants.",
        "Edit удерж.: клавиша Edit удерживается до отпускания кнопки\n"
        "(= «Подтверждать правку при отпускании»). Вместе: Edit нажимается кратко.\n"
        "Раздельно: Edit и выбор независимы."),
    "sl_threshold": ("Trigger threshold (analog triggers only)",
                     "Trigger-Schwellenwert (nur bei L2/R2)",
                     "Soglia trigger (solo trigger analogici)",
                     "Umbral del gatillo (solo analógicos)",
                     "Seuil de la gâchette (analogiques)",
                     "Порог курка (только аналоговые)"),
    "sl_delay": ("Delay Edit → Drag", "Verzögerung Edit → Drag", "Ritardo Edit → Drag",
                 "Retraso Edit → Drag", "Délai Edit → Drag", "Задержка Edit → Drag"),
    "sl_hold": ("Minimum key hold time", "Haltedauer der Tasten (Minimum)",
                "Durata minima pressione tasti", "Tiempo mínimo de pulsación",
                "Durée minimale d'appui", "Мин. время удержания клавиш"),
    "sl_cooldown": ("Cooldown between triggers", "Cooldown zwischen Auslösungen",
                    "Cooldown tra attivazioni", "Enfriamiento entre activaciones",
                    "Délai entre déclenchements", "Пауза между срабатываниями"),
    "live_title": ("Select trigger (analog value)", "Auswahl-Trigger (Analogwert)",
                   "Trigger selezione (valore analogico)", "Disparador de selección (analógico)",
                   "Déclencheur de sélection (analogique)", "Кнопка выбора (аналоговое знач.)"),
    "live_marker": ("Purple marker = threshold", "Violette Markierung = Schwellenwert",
                    "Marcatore viola = soglia", "Marca morada = umbral",
                    "Repère violet = seuil", "Фиолетовая метка = порог"),
    "led_edit": ("●  Edit input", "●  Edit-Eingang", "●  Input Edit", "●  Entrada Edit",
                 "●  Entrée Edit", "●  Вход Edit"),
    "led_drag": ("●  Select input", "●  Auswahl-Eingang", "●  Input selezione",
                 "●  Entrada selección", "●  Entrée sélection", "●  Вход выбора"),
    "btn_clear": ("Clear log", "Log leeren", "Svuota log", "Borrar registro", "Effacer",
                  "Очистить"),
    "btn_test": ("Test run (in 3 s)", "Testlauf (in 3 s)", "Test (tra 3 s)", "Prueba (en 3 s)",
                 "Test (dans 3 s)", "Тест (через 3 с)"),
    "btn_load": ("Load ...", "Laden ...", "Carica ...", "Cargar ...", "Charger ...",
                 "Загрузить ..."),
    "btn_save": ("Save as ...", "Speichern unter ...", "Salva come ...", "Guardar como ...",
                 "Enregistrer sous ...", "Сохранить как ..."),
    "btn_preset": ("Fortnite preset", "Fortnite-Preset", "Preset Fortnite", "Preset Fortnite",
                   "Préréglage Fortnite", "Пресет Fortnite"),
    "btn_reset": ("Default", "Standard", "Predefinito", "Predeterminado", "Par défaut",
                  "По умолч."),
    "admin_yes": ("Administrator: yes", "Administrator: ja", "Amministratore: sì",
                  "Administrador: sí", "Administrateur : oui", "Администратор: да"),
    "admin_no": ("Administrator: no", "Administrator: nein", "Amministratore: no",
                 "Administrador: no", "Administrateur : non", "Администратор: нет"),
    "btn_admin": ("Restart as admin", "Als Admin neu starten", "Riavvia come admin",
                  "Reiniciar como admin", "Relancer en admin", "Перезапуск от админа"),
    "profile_loaded": ("Profile loaded: {0}", "Profil geladen: {0}", "Profilo caricato: {0}",
                       "Perfil cargado: {0}", "Profil chargé : {0}", "Профиль загружен: {0}"),
    "profile_saved": ("Profile saved: {0}", "Profil gespeichert: {0}", "Profilo salvato: {0}",
                      "Perfil guardado: {0}", "Profil enregistré : {0}",
                      "Профиль сохранён: {0}"),
    "preset_loaded": (
        "Fortnite preset loaded. Check that the edit key matches your in-game binding.",
        "Fortnite-Preset geladen. Prüfe, ob die Edit-Taste zu deiner Ingame-Belegung passt.",
        "Preset Fortnite caricato. Controlla che il tasto Edit corrisponda a quello nel gioco.",
        "Preset de Fortnite cargado. Comprueba que la tecla Edit coincide con la del juego.",
        "Préréglage Fortnite chargé. Vérifiez que la touche Edit correspond à celle du jeu.",
        "Пресет Fortnite загружен. Проверьте, что клавиша Edit совпадает с игровой."),
    "defaults_restored": ("Default settings restored.", "Standardeinstellungen wiederhergestellt.",
                          "Impostazioni predefinite ripristinate.",
                          "Ajustes predeterminados restaurados.",
                          "Paramètres par défaut rétablis.", "Настройки по умолчанию восстановлены."),
    "admin_fail": ("Restart as administrator was cancelled or failed.",
                   "Neustart als Administrator wurde abgebrochen oder ist fehlgeschlagen.",
                   "Riavvio come amministratore annullato o non riuscito.",
                   "El reinicio como administrador se canceló o falló.",
                   "Le redémarrage en administrateur a été annulé ou a échoué.",
                   "Перезапуск от имени администратора отменён или не удался."),
    "dlg_load": ("Load profile", "Profil laden", "Carica profilo", "Cargar perfil",
                 "Charger un profil", "Загрузить профиль"),
    "dlg_save": ("Save profile", "Profil speichern", "Salva profilo", "Guardar perfil",
                 "Enregistrer le profil", "Сохранить профиль"),
    "ft_json": ("JSON profile", "JSON-Profil", "Profilo JSON", "Perfil JSON", "Profil JSON",
                "Профиль JSON"),
    "ft_all": ("All files", "Alle Dateien", "Tutti i file", "Todos los archivos",
               "Tous les fichiers", "Все файлы"),
    "err_load": ("Profile could not be loaded:\n{0}", "Profil konnte nicht geladen werden:\n{0}",
                 "Impossibile caricare il profilo:\n{0}", "No se pudo cargar el perfil:\n{0}",
                 "Impossible de charger le profil :\n{0}", "Не удалось загрузить профиль:\n{0}"),
    "err_save": ("Saving failed:\n{0}", "Speichern fehlgeschlagen:\n{0}",
                 "Salvataggio non riuscito:\n{0}", "Error al guardar:\n{0}",
                 "Échec de l'enregistrement :\n{0}", "Не удалось сохранить:\n{0}"),
    "capture_timeout": ("Capture cancelled (timeout).", "Erfassen abgebrochen (Zeitüberschreitung).",
                        "Rilevamento annullato (timeout).", "Captura cancelada (tiempo agotado).",
                        "Capture annulée (délai dépassé).", "Запись отменена (тайм-аут)."),
    "capture_no_ctrl": ("No controller connected - capture not possible.",
                        "Kein Controller verbunden - Erfassen nicht möglich.",
                        "Nessun controller collegato - rilevamento impossibile.",
                        "Ningún mando conectado - no se puede capturar.",
                        "Aucune manette connectée - capture impossible.",
                        "Контроллер не подключён - запись невозможна."),
    "captured_input": ("Controller input captured: {0}", "Controller-Eingabe erfasst: {0}",
                       "Input del controller rilevato: {0}", "Entrada del mando capturada: {0}",
                       "Entrée de la manette capturée : {0}", "Кнопка контроллера записана: {0}"),
    "captured_key": ("Key captured: {0}", "Taste erfasst: {0}", "Tasto rilevato: {0}",
                     "Tecla capturada: {0}", "Touche capturée : {0}", "Клавиша записана: {0}"),
    "key_unsupported": ("Key '{0}' is not supported.", "Taste '{0}' wird nicht unterstützt.",
                        "Il tasto '{0}' non è supportato.", "La tecla '{0}' no es compatible.",
                        "La touche '{0}' n'est pas prise en charge.",
                        "Клавиша '{0}' не поддерживается."),
    "macro_activated": ("Macro ACTIVATED{0}", "Makro AKTIVIERT{0}", "Macro ATTIVATA{0}",
                        "Macro ACTIVADA{0}", "Macro ACTIVÉE{0}", "Макрос ВКЛЮЧЁН{0}"),
    "macro_deactivated": ("Macro DEACTIVATED{0}", "Makro DEAKTIVIERT{0}", "Macro DISATTIVATA{0}",
                          "Macro DESACTIVADA{0}", "Macro DÉSACTIVÉE{0}", "Макрос ВЫКЛЮЧЕН{0}"),
    "test_wait": (
        "Test run starts in 3 seconds - switch to the game / target window now ...",
        "Testlauf startet in 3 Sekunden - wechsle jetzt ins Spiel/Zielfenster ...",
        "Il test parte tra 3 secondi - passa ora al gioco / alla finestra di destinazione ...",
        "La prueba empieza en 3 segundos - cambia ahora al juego / ventana de destino ...",
        "Le test démarre dans 3 secondes - passez maintenant au jeu / à la fenêtre cible ...",
        "Тест начнётся через 3 секунды - переключитесь на игру / целевое окно ..."),
    "test_send": ("Test run: sending sequence.", "Testlauf: sende Sequenz.",
                  "Test: invio della sequenza.", "Prueba: enviando secuencia.",
                  "Test : envoi de la séquence.", "Тест: отправка последовательности."),
    "log_ready": ("{0} ready. Toggle hotkey: {1}", "{0} bereit. Hotkey zum Umschalten: {1}",
                  "{0} pronto. Hotkey per attivare/disattivare: {1}",
                  "{0} listo. Atajo para activar/desactivar: {1}",
                  "{0} prêt. Raccourci pour activer/désactiver : {1}",
                  "{0} готов. Горячая клавиша переключения: {1}"),
    "log_fortnite": (
        "Fortnite: 'Confirm edit on release' must be ON in the game (sequence 'Hold edit').",
        "Fortnite: 'Bearbeitung beim Loslassen bestätigen' muss im Spiel AN sein (Ablauf 'Edit halten').",
        "Fortnite: 'Conferma modifica al rilascio' deve essere ATTIVO nel gioco (sequenza 'Edit tenuto').",
        "Fortnite: 'Confirmar edición al soltar' debe estar ACTIVADO en el juego (secuencia 'Mantener edit').",
        "Fortnite : « Confirmer l'édition au relâchement » doit être ACTIVÉ dans le jeu (séquence 'Edit maintenu').",
        "Fortnite: «Подтверждать правку при отпускании» должно быть ВКЛ в игре (режим 'Edit удерж.')."),
    "log_noadmin": (
        "Note: not running as administrator - games with admin rights may ignore the inputs.",
        "Hinweis: Nicht als Administrator gestartet - Spiele mit Admin-Rechten ignorieren evtl. die Eingaben.",
        "Nota: non avviato come amministratore - i giochi con diritti admin potrebbero ignorare gli input.",
        "Nota: no se ejecuta como administrador - los juegos con permisos de admin pueden ignorar las entradas.",
        "Remarque : non lancé en administrateur - les jeux avec droits admin peuvent ignorer les entrées.",
        "Примечание: запуск не от администратора - игры с правами админа могут игнорировать ввод."),
    "eng_started": ("Controller thread started - looking for a {0} controller ...",
                    "Controller-Thread gestartet - suche {0}-Controller ...",
                    "Thread controller avviato - ricerca controller {0} ...",
                    "Hilo del mando iniciado - buscando mando {0} ...",
                    "Thread manette démarré - recherche d'une manette {0} ...",
                    "Поток контроллера запущен - поиск контроллера {0} ..."),
    "eng_sdl_fail": ("pygame/SDL initialization failed: {0}",
                     "pygame/SDL-Initialisierung fehlgeschlagen: {0}",
                     "Inizializzazione pygame/SDL non riuscita: {0}",
                     "Falló la inicialización de pygame/SDL: {0}",
                     "Échec de l'initialisation pygame/SDL : {0}",
                     "Ошибка инициализации pygame/SDL: {0}"),
    "eng_connected": ("Controller connected: {0}", "Controller verbunden: {0}",
                      "Controller collegato: {0}", "Mando conectado: {0}",
                      "Manette connectée : {0}", "Контроллер подключён: {0}"),
    "eng_mismatch": ("Note: '{0}' does not look like a {1} controller - using it anyway.",
                     "Hinweis: '{0}' sieht nicht nach einem {1}-Controller aus - wird trotzdem verwendet.",
                     "Nota: '{0}' non sembra un controller {1} - viene usato comunque.",
                     "Nota: '{0}' no parece un mando {1} - se usará igualmente.",
                     "Remarque : '{0}' ne ressemble pas à une manette {1} - utilisée quand même.",
                     "Примечание: '{0}' не похож на контроллер {1} - используется всё равно."),
    "eng_disconnected": ("Controller disconnected.", "Controller getrennt.",
                         "Controller scollegato.", "Mando desconectado.",
                         "Manette déconnectée.", "Контроллер отключён."),
    "eng_search_err": ("Controller search: {0}", "Controller-Suche: {0}",
                       "Ricerca controller: {0}", "Búsqueda de mando: {0}",
                       "Recherche de manette : {0}", "Поиск контроллера: {0}"),
    "eng_loop_err": ("Error in controller loop: {0}", "Fehler im Controller-Loop: {0}",
                     "Errore nel ciclo del controller: {0}", "Error en el bucle del mando: {0}",
                     "Erreur dans la boucle de la manette : {0}", "Ошибка в цикле контроллера: {0}"),
    "eng_off": ("Input detected: {0}  (macro OFF - ignored)",
                "Eingabe erkannt: {0}  (Makro AUS - ignoriert)",
                "Input rilevato: {0}  (macro OFF - ignorato)",
                "Entrada detectada: {0}  (macro APAGADA - ignorada)",
                "Entrée détectée : {0}  (macro INACTIVE - ignorée)",
                "Обнаружен ввод: {0}  (макрос ВЫКЛ - игнорируется)"),
    "eng_cooldown": ("Input detected: {0}  (cooldown - ignored)",
                     "Eingabe erkannt: {0}  (Cooldown - ignoriert)",
                     "Input rilevato: {0}  (cooldown - ignorato)",
                     "Entrada detectada: {0}  (enfriamiento - ignorada)",
                     "Entrée détectée : {0}  (délai - ignorée)",
                     "Обнаружен ввод: {0}  (пауза - игнорируется)"),
    "eng_edit": ("{0}  ->  edit key [{1}]", "{0}  ->  Edit-Taste [{1}]",
                 "{0}  ->  tasto Edit [{1}]", "{0}  ->  tecla Edit [{1}]",
                 "{0}  ->  touche Edit [{1}]", "{0}  ->  клавиша Edit [{1}]"),
    "eng_seq_hold": ("{0}  ->  [{1}] HOLD + {2} ms + [{3}] ({4})",
                     "{0}  ->  [{1}] HALTEN + {2} ms + [{3}] ({4})",
                     "{0}  ->  [{1}] TIENI + {2} ms + [{3}] ({4})",
                     "{0}  ->  [{1}] MANTENER + {2} ms + [{3}] ({4})",
                     "{0}  ->  [{1}] MAINTENIR + {2} ms + [{3}] ({4})",
                     "{0}  ->  [{1}] УДЕРЖАНИЕ + {2} мс + [{3}] ({4})"),
    "eng_seq_comb": ("{0}  ->  [{1}] tap + {2} ms + [{3}] ({4})",
                     "{0}  ->  [{1}] tippen + {2} ms + [{3}] ({4})",
                     "{0}  ->  [{1}] tocco + {2} ms + [{3}] ({4})",
                     "{0}  ->  [{1}] pulsar + {2} ms + [{3}] ({4})",
                     "{0}  ->  [{1}] appui + {2} ms + [{3}] ({4})",
                     "{0}  ->  [{1}] нажатие + {2} мс + [{3}] ({4})"),
    "eng_seq_sep": ("{0}  ->  select [{1}] ({2})", "{0}  ->  Auswahl [{1}] ({2})",
                    "{0}  ->  selezione [{1}] ({2})", "{0}  ->  selección [{1}] ({2})",
                    "{0}  ->  sélection [{1}] ({2})", "{0}  ->  выбор [{1}] ({2})"),
    "eng_rel_hold": ("{0} released  ->  selection finished, edit confirmed",
                     "{0} losgelassen  ->  Auswahl beendet, Edit bestätigt",
                     "{0} rilasciato  ->  selezione terminata, modifica confermata",
                     "{0} soltado  ->  selección terminada, edición confirmada",
                     "{0} relâché  ->  sélection terminée, édition confirmée",
                     "{0} отпущено  ->  выбор завершён, правка подтверждена"),
    "eng_rel": ("{0} released  ->  [{1}] released", "{0} losgelassen  ->  [{1}] frei",
                "{0} rilasciato  ->  [{1}] rilasciato", "{0} soltado  ->  [{1}] liberada",
                "{0} relâché  ->  [{1}] relâchée", "{0} отпущено  ->  [{1}] отпущена"),
    "err_release": ("Error while releasing: {0}", "Fehler beim Loslassen: {0}",
                    "Errore nel rilascio: {0}", "Error al soltar: {0}",
                    "Erreur au relâchement : {0}", "Ошибка при отпускании: {0}"),
    "err_output": ("Output error: {0}", "Ausgabe-Fehler: {0}", "Errore di output: {0}",
                   "Error de salida: {0}", "Erreur de sortie : {0}", "Ошибка вывода: {0}"),
    "src_hotkey": ("Hotkey {0}", "Hotkey {0}", "Hotkey {0}", "Atajo {0}", "Raccourci {0}",
                   "Горячая клавиша {0}"),
    "src_controller": ("Controller ({0})", "Controller ({0})", "Controller ({0})",
                       "Mando ({0})", "Manette ({0})", "Контроллер ({0})"),
    "in_stick_l": ("left stick click", "Stick-Klick links", "clic stick sinistro",
                   "clic stick izquierdo", "clic stick gauche", "нажатие левого стика"),
    "in_stick_r": ("right stick click", "Stick-Klick rechts", "clic stick destro",
                   "clic stick derecho", "clic stick droit", "нажатие правого стика"),
    "in_dpad_up": ("D-Pad Up", "Steuerkreuz hoch", "D-Pad su", "Cruceta arriba", "Croix haut",
                   "D-pad вверх"),
    "in_dpad_down": ("D-Pad Down", "Steuerkreuz runter", "D-Pad giù", "Cruceta abajo",
                     "Croix bas", "D-pad вниз"),
    "in_dpad_left": ("D-Pad Left", "Steuerkreuz links", "D-Pad sinistra", "Cruceta izquierda",
                     "Croix gauche", "D-pad влево"),
    "in_dpad_right": ("D-Pad Right", "Steuerkreuz rechts", "D-Pad destra", "Cruceta derecha",
                      "Croix droite", "D-pad вправо"),
    "in_touchpad": ("Touchpad click", "Touchpad-Klick", "Clic touchpad", "Clic del touchpad",
                    "Clic pavé tactile", "Нажатие тачпада"),
}

KEY_NAMES = {
    "MOUSE_LEFT": ("Mouse Left", "Maus links", "Mouse sinistro", "Ratón izquierdo",
                   "Souris gauche", "Мышь левая"),
    "MOUSE_RIGHT": ("Mouse Right", "Maus rechts", "Mouse destro", "Ratón derecho",
                    "Souris droite", "Мышь правая"),
    "MOUSE_MIDDLE": ("Mouse Middle", "Maus Mitte", "Mouse centrale", "Ratón central",
                     "Souris milieu", "Мышь средняя"),
    "MOUSE_X1": ("Mouse X1 (back)", "Maus X1 (zurück)", "Mouse X1 (indietro)",
                 "Ratón X1 (atrás)", "Souris X1 (retour)", "Мышь X1 (назад)"),
    "MOUSE_X2": ("Mouse X2 (forward)", "Maus X2 (vor)", "Mouse X2 (avanti)",
                 "Ratón X2 (adelante)", "Souris X2 (avant)", "Мышь X2 (вперёд)"),
    "SPACE": ("Space", "Leertaste", "Spazio", "Espacio", "Espace", "Пробел"),
    "ENTER": ("Enter", "Enter", "Invio", "Intro", "Entrée", "Enter"),
    "TAB": ("Tab", "Tab", "Tab", "Tab", "Tab", "Tab"),
    "ESC": ("Esc", "Esc", "Esc", "Esc", "Échap", "Esc"),
    "BACKSPACE": ("Backspace", "Backspace", "Backspace", "Retroceso", "Retour arrière",
                  "Backspace"),
    "LSHIFT": ("Shift (left)", "Shift (links)", "Maiusc (sinistro)", "Mayús (izq.)",
               "Maj (gauche)", "Shift (лев.)"),
    "LCTRL": ("Ctrl (left)", "Strg (links)", "Ctrl (sinistro)", "Ctrl (izq.)",
              "Ctrl (gauche)", "Ctrl (лев.)"),
    "LALT": ("Alt (left)", "Alt (links)", "Alt (sinistro)", "Alt (izq.)", "Alt (gauche)",
             "Alt (лев.)"),
    "UP": ("Arrow Up", "Pfeil hoch", "Freccia su", "Flecha arriba", "Flèche haut",
           "Стрелка вверх"),
    "DOWN": ("Arrow Down", "Pfeil runter", "Freccia giù", "Flecha abajo", "Flèche bas",
             "Стрелка вниз"),
    "LEFT": ("Arrow Left", "Pfeil links", "Freccia sinistra", "Flecha izquierda",
             "Flèche gauche", "Стрелка влево"),
    "RIGHT": ("Arrow Right", "Pfeil rechts", "Freccia destra", "Flecha derecha",
              "Flèche droite", "Стрелка вправо"),
    "INSERT": ("Insert", "Einfg", "Ins", "Insertar", "Inser", "Insert"),
    "DELETE": ("Delete", "Entf", "Canc", "Supr", "Suppr", "Delete"),
    "HOME": ("Home", "Pos1", "Home", "Inicio", "Origine", "Home"),
    "END": ("End", "Ende", "Fine", "Fin", "Fin", "End"),
    "PGUP": ("Page Up", "Bild auf", "Pag su", "Re Pág", "Page préc.", "Page Up"),
    "PGDN": ("Page Down", "Bild ab", "Pag giù", "Av Pág", "Page suiv.", "Page Down"),
}


def set_language(code: str) -> None:
    _CUR["lang"] = code if code in LANG_IDX else "en"


def tr(key: str, *args) -> str:
    row = STRINGS.get(key)
    if row is None:
        return key
    idx = LANG_IDX.get(_CUR["lang"], 0)
    text = row[idx] if idx < len(row) else row[0]
    if args:
        try:
            return text.format(*args)
        except (IndexError, KeyError, ValueError):
            return text
    return text


def key_label(kid: str) -> str:
    row = KEY_NAMES.get(kid)
    if row is None:
        return kid
    idx = LANG_IDX.get(_CUR["lang"], 0)
    return row[idx] if idx < len(row) else row[0]


def detect_system_language() -> str:
    try:
        lid = ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF
        return {0x09: "en", 0x07: "de", 0x10: "it", 0x0A: "es", 0x0C: "fr",
                0x19: "ru"}.get(lid, "en")
    except Exception:  # noqa: BLE001
        return "en"


# =============================================================================
#  Windows API: SendInput via ctypes
# =============================================================================
user32 = ctypes.WinDLL("user32", use_last_error=True)
ULONG_PTR = ctypes.c_size_t

INPUT_MOUSE = 0
INPUT_KEYBOARD = 1
KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_SCANCODE = 0x0008


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ("uMsg", wintypes.DWORD),
        ("wParamL", wintypes.WORD),
        ("wParamH", wintypes.WORD),
    ]


class _INPUTUNION(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]


class INPUT(ctypes.Structure):
    _anonymous_ = ("u",)
    _fields_ = [("type", wintypes.DWORD), ("u", _INPUTUNION)]


user32.SendInput.argtypes = (wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int)
user32.SendInput.restype = wintypes.UINT
user32.MapVirtualKeyW.argtypes = (wintypes.UINT, wintypes.UINT)
user32.MapVirtualKeyW.restype = wintypes.UINT
user32.GetAsyncKeyState.argtypes = (ctypes.c_int,)
user32.GetAsyncKeyState.restype = ctypes.c_short


def _send(inp: INPUT) -> None:
    if user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT)) != 1:
        raise OSError("SendInput failed (error %d)" % ctypes.get_last_error())


def send_key(vk: int, extended: bool, up: bool, use_scancode: bool) -> None:
    flags = 0
    scan = 0
    w_vk = vk
    if use_scancode:
        scan = user32.MapVirtualKeyW(vk, 0)  # MAPVK_VK_TO_VSC
        if scan:
            flags |= KEYEVENTF_SCANCODE
            w_vk = 0
    if extended:
        flags |= KEYEVENTF_EXTENDEDKEY
    if up:
        flags |= KEYEVENTF_KEYUP
    inp = INPUT(type=INPUT_KEYBOARD)
    inp.ki = KEYBDINPUT(w_vk, scan, flags, 0, 0)
    _send(inp)


def send_mouse(flags: int, data: int = 0) -> None:
    inp = INPUT(type=INPUT_MOUSE)
    inp.mi = MOUSEINPUT(0, 0, data, flags, 0, 0)
    _send(inp)


# =============================================================================
#  Key table (output) and controller inputs
# =============================================================================
def _build_key_table():
    table = {}
    mouse = [
        ("MOUSE_LEFT", 0x0002, 0x0004, 0),
        ("MOUSE_RIGHT", 0x0008, 0x0010, 0),
        ("MOUSE_MIDDLE", 0x0020, 0x0040, 0),
        ("MOUSE_X1", 0x0080, 0x0100, 1),
        ("MOUSE_X2", 0x0080, 0x0100, 2),
    ]
    for name, down, up, data in mouse:
        table[name] = ("mouse", down, up, data)

    letters = [chr(c) for c in range(ord("A"), ord("Z") + 1)]
    digits = [str(i) for i in range(10)]
    fkeys = ["F%d" % i for i in range(1, 13)]
    for c in letters + digits:
        table[c] = ("key", ord(c), False)
    for i, n in enumerate(fkeys, start=1):
        table[n] = ("key", 0x6F + i, False)

    specials = [
        ("SPACE", 0x20, False), ("ENTER", 0x0D, False), ("TAB", 0x09, False),
        ("ESC", 0x1B, False), ("BACKSPACE", 0x08, False),
        ("LSHIFT", 0xA0, False), ("LCTRL", 0xA2, False), ("LALT", 0xA4, False),
        ("UP", 0x26, True), ("DOWN", 0x28, True), ("LEFT", 0x25, True),
        ("RIGHT", 0x27, True), ("INSERT", 0x2D, True), ("DELETE", 0x2E, True),
        ("HOME", 0x24, True), ("END", 0x23, True), ("PGUP", 0x21, True),
        ("PGDN", 0x22, True),
    ]
    for name, vk, ext in specials:
        table[name] = ("key", vk, ext)

    mouse_names = [m[0] for m in mouse]
    special_names = [s[0] for s in specials]
    output_choices = mouse_names + letters + digits + fkeys + special_names
    hotkey_choices = fkeys + letters + digits + special_names
    return table, output_choices, hotkey_choices


KEY_TABLE, OUTPUT_CHOICES, HOTKEY_CHOICES = _build_key_table()

VK_TO_ID = {}
for _kid, _spec in KEY_TABLE.items():
    if _spec[0] == "key":
        VK_TO_ID.setdefault(_spec[1], _kid)

KEYSYM_MAP = {
    "space": "SPACE", "Return": "ENTER", "KP_Enter": "ENTER", "Tab": "TAB",
    "Escape": "ESC", "BackSpace": "BACKSPACE",
    "Shift_L": "LSHIFT", "Shift_R": "LSHIFT",
    "Control_L": "LCTRL", "Control_R": "LCTRL", "Alt_L": "LALT", "Alt_R": "LALT",
    "Up": "UP", "Down": "DOWN", "Left": "LEFT", "Right": "RIGHT",
    "Insert": "INSERT", "Delete": "DELETE", "Home": "HOME", "End": "END",
    "Prior": "PGUP", "Next": "PGDN",
}

# SDL GameController indices (identical for PlayStation and Xbox controllers)
CONTROLLER_INPUTS = {
    "L3": ("btn", 7),
    "R3": ("btn", 8),
    "L2": ("axis", 4),
    "R2": ("axis", 5),
    "L1": ("btn", 9),
    "R1": ("btn", 10),
    "SOUTH": ("btn", 0),
    "EAST": ("btn", 1),
    "WEST": ("btn", 2),
    "NORTH": ("btn", 3),
    "BACK": ("btn", 4),
    "GUIDE": ("btn", 5),
    "START": ("btn", 6),
    "DPAD_UP": ("btn", 11),
    "DPAD_DOWN": ("btn", 12),
    "DPAD_LEFT": ("btn", 13),
    "DPAD_RIGHT": ("btn", 14),
    "TOUCHPAD": ("btn", 20),
}

PS_NAMES = {"L3": "L3", "R3": "R3", "L2": "L2", "R2": "R2", "L1": "L1", "R1": "R1",
            "SOUTH": "Cross (X)", "EAST": "Circle (O)", "WEST": "Square",
            "NORTH": "Triangle", "BACK": "Share", "GUIDE": "PS", "START": "Options"}
XBOX_NAMES = {"L3": "LS", "R3": "RS", "L2": "LT", "R2": "RT", "L1": "LB", "R1": "RB",
              "SOUTH": "A", "EAST": "B", "WEST": "X", "NORTH": "Y", "BACK": "View",
              "GUIDE": "Xbox", "START": "Menu"}

CONTROLLER_TYPES = ("playstation", "xbox")


def ctrl_type_name(ctype: str) -> str:
    return "Xbox" if ctype == "xbox" else "PlayStation"


def input_ids(ctype: str):
    ids = ["NONE"] + list(CONTROLLER_INPUTS)
    if ctype == "xbox":
        ids.remove("TOUCHPAD")
    return ids


def input_label(cid: str, ctype: str) -> str:
    if cid == "NONE":
        return tr("none")
    names = XBOX_NAMES if ctype == "xbox" else PS_NAMES
    base = names.get(cid)
    if base is None:
        return tr("in_" + cid.lower())
    if cid == "L3":
        return "%s (%s)" % (base, tr("in_stick_l"))
    if cid == "R3":
        return "%s (%s)" % (base, tr("in_stick_r"))
    return base


def guess_ctrl_type(name: str) -> str:
    n = (name or "").lower()
    if any(k in n for k in ("xbox", "x-box", "xinput")):
        return "xbox"
    if any(k in n for k in ("ps3", "ps4", "ps5", "dualshock", "dualsense", "playstation",
                            "wireless controller", "sony")):
        return "playstation"
    return "other"


# Legacy (German, pre-V2) values -> new IDs, so old settings and profiles keep working
LEGACY_INPUTS = {
    "— keine —": "NONE",
    "L3 (Stick-Klick links)": "L3", "R3 (Stick-Klick rechts)": "R3",
    "L2 (Trigger links)": "L2", "R2 (Trigger rechts)": "R2",
    "L1 (Schulter links)": "L1", "R1 (Schulter rechts)": "R1",
    "Cross (X)": "SOUTH", "Circle (O)": "EAST", "Square": "WEST", "Triangle": "NORTH",
    "Share": "BACK", "PS-Taste": "GUIDE", "Options": "START",
    "D-Pad hoch": "DPAD_UP", "D-Pad runter": "DPAD_DOWN",
    "D-Pad links": "DPAD_LEFT", "D-Pad rechts": "DPAD_RIGHT",
    "Touchpad-Klick": "TOUCHPAD",
}
LEGACY_KEYS = {
    "Maus links": "MOUSE_LEFT", "Maus rechts": "MOUSE_RIGHT", "Maus Mitte": "MOUSE_MIDDLE",
    "Maus X1 (zurück)": "MOUSE_X1", "Maus X2 (vor)": "MOUSE_X2",
    "Leertaste": "SPACE", "Enter": "ENTER", "Tab": "TAB", "Esc": "ESC",
    "Backspace": "BACKSPACE", "Shift (links)": "LSHIFT", "Strg (links)": "LCTRL",
    "Alt (links)": "LALT", "Pfeil hoch": "UP", "Pfeil runter": "DOWN",
    "Pfeil links": "LEFT", "Pfeil rechts": "RIGHT", "Einfg": "INSERT", "Entf": "DELETE",
    "Pos1": "HOME", "Ende": "END", "Bild auf": "PGUP", "Bild ab": "PGDN",
}
LEGACY_SEQ = {"Getrennt": "separate", "Kombiniert": "combined", "Edit halten": "hold_edit"}
LEGACY_DRAG = {"Halten": "hold", "Klick": "click"}

RANGES = {
    "threshold": (5, 95),
    "delay_edit_drag": (0, 500),
    "hold_ms": (5, 300),
    "cooldown_ms": (0, 1000),
}

APP_FIELDS = ("language", "controller_type", "setup_done")


# =============================================================================
#  Configuration
# =============================================================================
@dataclass
class Config:
    trigger_edit: str = "NONE"
    trigger_drag: str = "L3"
    trigger_toggle: str = "NONE"
    out_edit: str = "F"
    out_drag: str = "MOUSE_LEFT"
    drag_mode: str = "hold"            # "hold" | "click"
    sequence_mode: str = "hold_edit"   # "separate" | "combined" | "hold_edit"
    threshold: int = 50
    delay_edit_drag: int = 100
    hold_ms: int = 60
    cooldown_ms: int = 100
    hotkey: str = "F8"
    use_scancode: bool = True
    language: str = "en"
    controller_type: str = "playstation"
    setup_done: bool = False

    def validate(self) -> "Config":
        d = Config.__dataclass_fields__
        if self.language not in LANG_IDX:
            self.language = "en"
        if self.controller_type not in CONTROLLER_TYPES:
            self.controller_type = "playstation"
        self.setup_done = bool(self.setup_done)
        choices = input_ids(self.controller_type)
        for f in ("trigger_edit", "trigger_drag", "trigger_toggle"):
            v = getattr(self, f)
            v = LEGACY_INPUTS.get(v, v) if isinstance(v, str) else None
            setattr(self, f, v if v in choices else d[f].default)
        for f in ("out_edit", "out_drag"):
            v = getattr(self, f)
            v = LEGACY_KEYS.get(v, v) if isinstance(v, str) else None
            setattr(self, f, v if v in OUTPUT_CHOICES else d[f].default)
        hk = self.hotkey
        hk = LEGACY_KEYS.get(hk, hk) if isinstance(hk, str) else None
        self.hotkey = hk if hk in HOTKEY_CHOICES else "F8"
        dm = self.drag_mode
        dm = LEGACY_DRAG.get(dm, dm) if isinstance(dm, str) else None
        self.drag_mode = dm if dm in ("hold", "click") else "hold"
        sq = self.sequence_mode
        sq = LEGACY_SEQ.get(sq, sq) if isinstance(sq, str) else None
        self.sequence_mode = sq if sq in SEQUENCE_MODES else "hold_edit"
        for f, (lo, hi) in RANGES.items():
            try:
                v = int(round(float(getattr(self, f))))
            except (TypeError, ValueError):
                v = d[f].default
            setattr(self, f, max(lo, min(hi, v)))
        self.use_scancode = bool(self.use_scancode)
        return self

    @classmethod
    def from_dict(cls, data: dict) -> "Config":
        known = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in data.items() if k in known}).validate()

    def update_from(self, other: "Config", app: bool = True) -> None:
        for f in fields(self):
            if not app and f.name in APP_FIELDS:
                continue
            setattr(self, f.name, getattr(other, f.name))

    def save(self, path: Path, app: bool = True) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        data = asdict(self)
        if not app:
            for k in APP_FIELDS:
                data.pop(k, None)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2, ensure_ascii=False)

    @classmethod
    def load(cls, path: Path) -> "Config":
        try:
            with open(path, "r", encoding="utf-8") as fh:
                return cls.from_dict(json.load(fh))
        except (OSError, ValueError, TypeError, AttributeError):
            return cls()


# =============================================================================
#  Output worker (keyboard/mouse emulation in its own thread)
# =============================================================================
class OutputWorker:
    """Executes macro commands sequentially so the controller loop never blocks."""

    def __init__(self, cfg: Config, ui_q: queue.Queue):
        self.cfg = cfg
        self.ui = ui_q
        self.q = queue.Queue()
        self._lock = threading.RLock()
        self._held = None          # held select/drag key
        self._edit_held = None     # held edit key
        self._held_at = 0.0
        self._gen = 0
        self._last_edit_done = -1e9
        self.thread = threading.Thread(target=self._run, daemon=True, name="OutputWorker")

    # --- control -----------------------------------------------------------
    def start(self) -> None:
        self.thread.start()

    def submit(self, cmd: str) -> None:
        self.q.put(cmd)

    def shutdown(self) -> None:
        self.release_all()
        self.q.put(None)

    def release_all(self) -> None:
        """Aborts running sequences and releases all held keys immediately."""
        self._gen += 1
        try:
            while True:
                self.q.get_nowait()
        except queue.Empty:
            pass
        self._release_held()

    # --- low level ---------------------------------------------------------
    @staticmethod
    def _emit(name: str, up: bool, scan: bool) -> None:
        spec = KEY_TABLE.get(name)
        if spec is None:
            raise ValueError("Unknown key: %s" % name)
        if spec[0] == "key":
            send_key(spec[1], spec[2], up, scan)
        else:
            send_mouse(spec[2] if up else spec[1], spec[3])

    def _tap(self, name: str) -> None:
        scan = self.cfg.use_scancode
        self._emit(name, False, scan)
        try:
            time.sleep(self.cfg.hold_ms / 1000.0)
        finally:
            self._emit(name, True, scan)

    def _hold(self, name: str, gen=None) -> None:
        with self._lock:
            if gen is not None and gen != self._gen:
                return
            if self._held is None:
                scan = self.cfg.use_scancode
                self._emit(name, False, scan)
                self._held = (name, scan)
                self._held_at = time.perf_counter()

    def _hold_edit(self, gen=None) -> None:
        with self._lock:
            if gen is not None and gen != self._gen:
                return
            if self._edit_held is None:
                scan = self.cfg.use_scancode
                name = self.cfg.out_edit
                self._emit(name, False, scan)
                self._edit_held = (name, scan)
                self._held_at = time.perf_counter()

    def _release_held(self, min_hold: bool = False) -> None:
        # Normal release: respect the minimum hold time (games miss very short clicks)
        if min_hold and (self._held is not None or self._edit_held is not None):
            wait = self.cfg.hold_ms / 1000.0 - (time.perf_counter() - self._held_at)
            if wait > 0:
                time.sleep(wait)
        with self._lock:
            had_mouse = self._held is not None
            # 1. select/drag key up
            if self._held is not None:
                name, scan = self._held
                self._held = None
                try:
                    self._emit(name, True, scan)
                except Exception as exc:  # noqa: BLE001
                    self.ui.put(("log", tr("err_release", exc), "error"))
            # 2. then edit key up (= confirm edit)
            if self._edit_held is not None:
                if had_mouse and min_hold:
                    time.sleep(0.02)
                name, scan = self._edit_held
                self._edit_held = None
                try:
                    self._emit(name, True, scan)
                except Exception as exc:  # noqa: BLE001
                    self.ui.put(("log", tr("err_release", exc), "error"))

    def _sleep(self, seconds: float, gen: int) -> bool:
        if seconds > 0:
            time.sleep(seconds)
        return gen == self._gen

    # --- macro commands ----------------------------------------------------
    def _cmd_edit(self) -> None:
        self._tap(self.cfg.out_edit)
        self._last_edit_done = time.perf_counter()

    def _cmd_drag_press(self) -> None:
        gen = self._gen
        cfg = self.cfg
        delay = cfg.delay_edit_drag / 1000.0
        mode = cfg.sequence_mode
        if mode == "combined":
            self._cmd_edit()
            if not self._sleep(delay, gen):
                return
        elif mode == "hold_edit":
            self._hold_edit(gen)
            if not self._sleep(delay, gen):
                return
        else:
            remaining = delay - (time.perf_counter() - self._last_edit_done)
            if remaining > 0 and not self._sleep(remaining, gen):
                return
        if gen != self._gen:
            return
        if cfg.drag_mode == "hold":
            self._hold(cfg.out_drag, gen)
        else:
            self._tap(cfg.out_drag)

    def _cmd_drag_release(self) -> None:
        self._release_held(min_hold=True)

    def _run(self) -> None:
        while True:
            cmd = self.q.get()
            if cmd is None:
                break
            try:
                if cmd == "edit":
                    self._cmd_edit()
                elif cmd == "drag_press":
                    self._cmd_drag_press()
                elif cmd == "drag_release":
                    self._cmd_drag_release()
            except Exception as exc:  # noqa: BLE001
                self.ui.put(("log", tr("err_output", exc), "error"))


# =============================================================================
#  Controller engine (own daemon thread)
# =============================================================================
class ControllerEngine:
    POLL = 0.002  # about 500 Hz

    def __init__(self, cfg: Config, out: OutputWorker, ui_q: queue.Queue):
        self.cfg = cfg
        self.out = out
        self.q = ui_q
        self.enabled = False
        self.thread = threading.Thread(target=self._run, daemon=True, name="ControllerLoop")
        self._stop_evt = threading.Event()
        self._reconnect = threading.Event()
        self._ctrl = None
        self._in_state = {"edit": False, "drag": False, "toggle": False}
        self._accepted = {"edit": False, "drag": False}
        self._last_fire = {"edit": -1e9, "drag": -1e9}
        self._hotkey_prev = False
        self._cap_lock = threading.Lock()
        self._cap_target = None
        self._cap_deadline = 0.0
        self._last_err = ""

    # --- public API --------------------------------------------------------
    def start(self) -> None:
        self.thread.start()

    def stop(self) -> None:
        self._stop_evt.set()
        self.thread.join(timeout=1.0)

    def request_reconnect(self) -> None:
        self._reconnect.set()

    def set_enabled(self, value: bool, source: str = "") -> None:
        if value == self.enabled:
            return
        self.enabled = value
        if not value:
            self.out.release_all()
        self.q.put(("enabled", value, source))

    def toggle(self, source: str = "GUI") -> None:
        self.set_enabled(not self.enabled, source)

    def request_capture(self, target: str, timeout: float = 8.0) -> None:
        with self._cap_lock:
            self._cap_target = target
            self._cap_deadline = time.perf_counter() + timeout

    def cancel_capture(self) -> None:
        with self._cap_lock:
            self._cap_target = None

    # --- internal ----------------------------------------------------------
    def _log(self, text: str, level: str = "info") -> None:
        self.q.put(("log", text, level))

    def _lbl(self, cid: str) -> str:
        return input_label(cid, self.cfg.controller_type)

    def _run(self) -> None:
        try:
            pygame.display.init()
            sdl_controller.init()
        except Exception as exc:  # noqa: BLE001
            self._log(tr("eng_sdl_fail", exc), "error")
            return
        self._log(tr("eng_started", ctrl_type_name(self.cfg.controller_type)), "info")

        last_scan = 0.0
        last_live = 0.0
        while not self._stop_evt.is_set():
            now = time.perf_counter()
            try:
                pygame.event.pump()
                pygame.event.clear()
            except Exception:  # noqa: BLE001
                pass

            if self._reconnect.is_set():
                self._reconnect.clear()
                if self._ctrl is not None:
                    self._on_disconnect(quiet=True)
                last_scan = 0.0

            if self._ctrl is not None:
                try:
                    alive = self._ctrl.attached()
                except Exception:  # noqa: BLE001
                    alive = False
                if not alive:
                    self._on_disconnect()
            if self._ctrl is None and now - last_scan > 1.0:
                last_scan = now
                self._try_connect()

            self._poll_hotkey()
            try:
                self._process(now, last_live)
            except Exception as exc:  # noqa: BLE001
                if str(exc) != self._last_err:
                    self._last_err = str(exc)
                    self._log(tr("eng_loop_err", exc), "error")
            if now - last_live >= 0.04:
                last_live = now
            time.sleep(self.POLL)

        self.out.release_all()
        try:
            pygame.quit()
        except Exception:  # noqa: BLE001
            pass

    @staticmethod
    def _name_of(index: int) -> str:
        try:
            name = sdl_controller.name_forindex(index)
            if isinstance(name, bytes):
                name = name.decode("utf-8", "replace")
            return name or "Controller"
        except Exception:  # noqa: BLE001
            return "Controller"

    def _try_connect(self) -> None:
        try:
            cands = []
            for i in range(sdl_controller.get_count()):
                if sdl_controller.is_controller(i):
                    cands.append((i, self._name_of(i)))
            if not cands:
                return
            want = self.cfg.controller_type
            pick = None
            for c in cands:
                if guess_ctrl_type(c[1]) == want:
                    pick = c
                    break
            mismatch = pick is None
            if pick is None:
                pick = cands[0]
            self._ctrl = sdl_controller.Controller(pick[0])
            name = pick[1]
            self.q.put(("controller", True, name))
            self._log(tr("eng_connected", name), "ok")
            guess = guess_ctrl_type(name)
            if mismatch and guess not in ("other", want):
                self._log(tr("eng_mismatch", name, ctrl_type_name(want)), "warn")
        except Exception as exc:  # noqa: BLE001
            self._ctrl = None
            if str(exc) != self._last_err:
                self._last_err = str(exc)
                self._log(tr("eng_search_err", exc), "warn")

    def _on_disconnect(self, quiet: bool = False) -> None:
        try:
            self._ctrl.quit()
        except Exception:  # noqa: BLE001
            pass
        self._ctrl = None
        for k in self._in_state:
            self._in_state[k] = False
        self.out.release_all()
        self.q.put(("controller", False, ""))
        if not quiet:
            self._log(tr("eng_disconnected"), "warn")

    def _poll_hotkey(self) -> None:
        spec = KEY_TABLE.get(self.cfg.hotkey)
        if not spec or spec[0] != "key":
            return
        pressed = bool(user32.GetAsyncKeyState(spec[1]) & 0x8000)
        if pressed and not self._hotkey_prev:
            self.toggle(tr("src_hotkey", key_label(self.cfg.hotkey)))
        self._hotkey_prev = pressed

    @staticmethod
    def _read(ctrl, spec) -> float:
        try:
            if spec[0] == "axis":
                return max(0.0, min(1.0, ctrl.get_axis(spec[1]) / 32767.0))
            return 1.0 if ctrl.get_button(spec[1]) else 0.0
        except Exception:  # noqa: BLE001
            return 0.0

    def _is_active(self, key: str, spec, ctrl) -> bool:
        if spec is None:
            return False
        v = self._read(ctrl, spec)
        if spec[0] == "axis":
            thr = self.cfg.threshold / 100.0
            if self._in_state[key]:  # hysteresis against flicker
                return v >= max(thr - 0.08, 0.02)
            return v >= thr
        return v >= 0.5

    def _check_capture(self, ctrl) -> bool:
        with self._cap_lock:
            target = self._cap_target
            deadline = self._cap_deadline
        if target is None:
            return False
        if time.perf_counter() > deadline:
            self.cancel_capture()
            self.q.put(("capture_end", target, None))
            return True
        if ctrl is not None:
            for cid in input_ids(self.cfg.controller_type):
                spec = CONTROLLER_INPUTS.get(cid)
                if spec is not None and self._read(ctrl, spec) >= 0.6:
                    self.cancel_capture()
                    self.q.put(("captured", target, cid))
                    return True
        return True

    def _process(self, now: float, last_live: float) -> None:
        ctrl = self._ctrl
        capturing = self._check_capture(ctrl)
        if ctrl is None:
            if now - last_live >= 0.04:
                self.q.put(("live", 0.0, False, False))
            return

        cfg = self.cfg
        specs = {
            "edit": CONTROLLER_INPUTS.get(cfg.trigger_edit),
            "drag": CONTROLLER_INPUTS.get(cfg.trigger_drag),
            "toggle": CONTROLLER_INPUTS.get(cfg.trigger_toggle),
        }
        for key in ("edit", "drag", "toggle"):
            cur = self._is_active(key, specs[key], ctrl)
            prev = self._in_state[key]
            self._in_state[key] = cur
            if capturing:
                continue
            if cur and not prev:
                self._on_press(key, now)
            elif prev and not cur:
                self._on_release(key)

        if now - last_live >= 0.04:
            v = self._read(ctrl, specs["drag"]) if specs["drag"] else 0.0
            self.q.put(("live", v, self._in_state["edit"], self._in_state["drag"]))

    def _on_press(self, key: str, now: float) -> None:
        cfg = self.cfg
        if key == "toggle":
            self.toggle(tr("src_controller", self._lbl(cfg.trigger_toggle)))
            return
        label = self._lbl(cfg.trigger_edit if key == "edit" else cfg.trigger_drag)
        if not self.enabled:
            self._log(tr("eng_off", label), "dim")
            return
        if now - self._last_fire[key] < cfg.cooldown_ms / 1000.0:
            self._accepted[key] = False
            self._log(tr("eng_cooldown", label), "dim")
            return
        self._last_fire[key] = now
        self._accepted[key] = True
        k_edit = key_label(cfg.out_edit)
        k_drag = key_label(cfg.out_drag)
        mode_txt = tr("mode_hold") if cfg.drag_mode == "hold" else tr("mode_click")
        if key == "edit":
            self._log(tr("eng_edit", label, k_edit), "input")
            self.out.submit("edit")
        else:
            if cfg.sequence_mode == "hold_edit":
                self._log(tr("eng_seq_hold", label, k_edit, cfg.delay_edit_drag, k_drag,
                             mode_txt), "input")
            elif cfg.sequence_mode == "combined":
                self._log(tr("eng_seq_comb", label, k_edit, cfg.delay_edit_drag, k_drag,
                             mode_txt), "input")
            else:
                self._log(tr("eng_seq_sep", label, k_drag, mode_txt), "input")
            self.out.submit("drag_press")

    def _on_release(self, key: str) -> None:
        if key == "drag" and self._accepted["drag"]:
            self._accepted["drag"] = False
            self.out.submit("drag_release")
            label = self._lbl(self.cfg.trigger_drag)
            if self.cfg.sequence_mode == "hold_edit":
                self._log(tr("eng_rel_hold", label), "action")
            else:
                self._log(tr("eng_rel", label, key_label(self.cfg.out_drag)), "action")


# =============================================================================
#  Helpers
# =============================================================================
def is_admin() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:  # noqa: BLE001
        return False


def relaunch_as_admin() -> bool:
    try:
        exe = sys.executable
        if getattr(sys, "frozen", False):
            params = " ".join('"%s"' % a for a in sys.argv[1:])
        else:
            params = " ".join('"%s"' % a for a in sys.argv)
        return ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, params, None, 1) > 32
    except Exception:  # noqa: BLE001
        return False


# =============================================================================
#  GUI
# =============================================================================
class App(ctk.CTk):
    def __init__(self) -> None:
        ctk.set_appearance_mode("dark")
        super().__init__()
        self.title(APP_NAME)
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        w = min(1140, sw - 40)
        h = min(900, sh - 90)
        self.geometry("%dx%d+%d+%d" % (w, h, max(0, (sw - w) // 2), max(0, (sh - h) // 2 - 20)))
        self.minsize(min(1060, w), min(760, h))
        self.configure(fg_color=BG)

        self.cfg = Config.load(SETTINGS_FILE)
        if not self.cfg.setup_done:
            self.cfg.language = detect_system_language()
        set_language(self.cfg.language)

        self.ui_q = queue.Queue()
        self.out = OutputWorker(self.cfg, self.ui_q)
        self.engine = ControllerEngine(self.cfg, self.out, self.ui_q)

        self.connected = False
        self.ctrl_name = ""
        self._ctrl_capture = None
        self._kb_capture = None
        self._bar_active = False
        self._main_ready = False
        self._log_hist = deque(maxlen=300)
        self._pending_lang = self.cfg.language
        self._pending_ctrl = self.cfg.controller_type
        self.profile_name = "settings.json"
        self.vars = {}
        self.maps = {}
        self.opts = {}

        self.f_body = ctk.CTkFont(family="Segoe UI", size=13)
        self.f_body_b = ctk.CTkFont(family="Segoe UI", size=14, weight="bold")
        self.f_small = ctk.CTkFont(family="Segoe UI", size=11)
        self.f_title = ctk.CTkFont(family="Segoe UI", size=26, weight="bold")
        self.f_badge = ctk.CTkFont(family="Segoe UI", size=13, weight="bold")
        self.f_card = ctk.CTkFont(family="Segoe UI", size=13, weight="bold")
        self.f_mono = ctk.CTkFont(family="Consolas", size=12)

        self.bind("<KeyPress>", self._on_keypress, add="+")
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        self.out.start()
        self.engine.start()
        self.after(30, self._poll)

        if self.cfg.setup_done:
            self._show_main()
            self._announce()
        else:
            self._show_welcome()

    # ------------------------------------------------------------------ helpers
    def _announce(self) -> None:
        self.log(tr("log_ready", APP_NAME, key_label(self.cfg.hotkey)), "info")
        self.log(tr("log_fortnite"), "warn")
        if not is_admin():
            self.log(tr("log_noadmin"), "warn")

    def _clear_root(self) -> None:
        self._main_ready = False
        for wdg in self.winfo_children():
            try:
                wdg.destroy()
            except Exception:  # noqa: BLE001
                pass
        for r in range(6):
            self.grid_rowconfigure(r, weight=0)
        self.grid_columnconfigure(0, weight=1)

    # ------------------------------------------------------------------ welcome
    def _open_setup(self) -> None:
        self._pending_lang = self.cfg.language
        self._pending_ctrl = self.cfg.controller_type
        self._end_ctrl_capture(cancel=True)
        self._end_kb_capture()
        self._show_welcome()

    def _pick_lang(self, code: str) -> None:
        self._pending_lang = code
        set_language(code)
        self._show_welcome()

    def _pick_ctrl(self, ctype: str) -> None:
        self._pending_ctrl = ctype
        self._show_welcome()

    def _show_welcome(self) -> None:
        self._clear_root()
        self.grid_rowconfigure(0, weight=1)

        card = ctk.CTkFrame(self, fg_color=CARD, corner_radius=22,
                            border_width=1, border_color=CARD_BORDER)
        card.grid(row=0, column=0, padx=30, pady=24)

        head = ctk.CTkFrame(card, fg_color="transparent")
        head.pack(pady=(34, 0))
        ctk.CTkLabel(head, text="qfjw's Macro Maker", font=self.f_title,
                     text_color=TEXT).pack(side="left")
        ctk.CTkLabel(head, text=" V2 ", font=self.f_badge, text_color="white",
                     fg_color=ACCENT, corner_radius=8).pack(side="left", padx=(10, 0), pady=(4, 0))
        ctk.CTkLabel(card, text=tr("w_welcome"), font=self.f_card,
                     text_color=ACCENT_SOFT).pack(pady=(6, 20))

        ctk.CTkLabel(card, text=tr("w_lang"), font=self.f_body_b,
                     text_color=TEXT).pack(pady=(0, 6))
        lang_grid = ctk.CTkFrame(card, fg_color="transparent")
        lang_grid.pack(padx=40)
        for n, (code, name) in enumerate(LANGS):
            sel = code == self._pending_lang
            b = ctk.CTkButton(
                lang_grid, text=name, width=170, height=42, corner_radius=12,
                font=self.f_body_b, fg_color=ACCENT if sel else FIELD,
                hover_color=ACCENT_LIGHT if sel else FIELD_HOVER, border_width=1,
                border_color=ACCENT_LIGHT if sel else CARD_BORDER,
                text_color="white" if sel else TEXT,
                command=lambda c=code: self._pick_lang(c))
            b.grid(row=n // 3, column=n % 3, padx=6, pady=6)

        ctk.CTkLabel(card, text=tr("w_ctrl"), font=self.f_body_b,
                     text_color=TEXT).pack(pady=(22, 6))
        ctrl_row = ctk.CTkFrame(card, fg_color="transparent")
        ctrl_row.pack(padx=40)
        options = (("playstation", "PlayStation\nDualShock 4 / DualSense"),
                   ("xbox", "Xbox\nXbox 360 / One / Series"))
        for n, (ctype, text) in enumerate(options):
            sel = ctype == self._pending_ctrl
            b = ctk.CTkButton(
                ctrl_row, text=text, width=270, height=76, corner_radius=14,
                font=self.f_body_b, fg_color=ACCENT if sel else FIELD,
                hover_color=ACCENT_LIGHT if sel else FIELD_HOVER, border_width=1,
                border_color=ACCENT_LIGHT if sel else CARD_BORDER,
                text_color="white" if sel else TEXT,
                command=lambda t=ctype: self._pick_ctrl(t))
            b.grid(row=0, column=n, padx=8, pady=6)

        ctk.CTkLabel(card, text=tr("w_disclaimer"), font=self.f_small, text_color=AMBER,
                     wraplength=580, justify="center").pack(padx=40, pady=(22, 8))

        btn_text = tr("w_apply") if self.cfg.setup_done else tr("w_start")
        ctk.CTkButton(card, text=btn_text, width=300, height=50, corner_radius=25,
                      font=ctk.CTkFont(family="Segoe UI", size=16, weight="bold"),
                      fg_color=ACCENT, hover_color=ACCENT_LIGHT, text_color="white",
                      command=self._finish_setup).pack(pady=(10, 6))
        ctk.CTkLabel(card, text=tr("w_later"), font=self.f_small,
                     text_color=MUTED).pack(pady=(4, 28))

    def _finish_setup(self) -> None:
        old_type = self.cfg.controller_type
        self.cfg.language = self._pending_lang
        self.cfg.controller_type = self._pending_ctrl
        self.cfg.setup_done = True
        self.cfg.validate()
        set_language(self.cfg.language)
        try:
            self.cfg.save(SETTINGS_FILE)
        except OSError:
            pass
        if old_type != self.cfg.controller_type:
            self.engine.request_reconnect()
        self._show_main()
        self._announce()

    # ------------------------------------------------------------------ main screen
    def _show_main(self) -> None:
        self._clear_root()
        self._end_ctrl_capture(cancel=True)
        self._kb_capture = None
        self._bar_active = False
        self.grid_rowconfigure(3, weight=1)
        self._build_vars()
        self._build_ui()
        self._cfg_to_ui()
        for entry in self._log_hist:
            self._write_log(*entry)
        self._main_ready = True
        self._style_toggle(self.engine.enabled)
        self._apply_status()

    def _choice_var(self, field: str, options) -> None:
        i2d = {i: d for i, d in options}
        d2i = {d: i for i, d in options}
        current = getattr(self.cfg, field)
        var = tk.StringVar(value=i2d.get(current, options[0][1]))

        def cb(*_a, fld=field, var=var, d2i=d2i):
            val = d2i.get(var.get())
            if val is not None:
                setattr(self.cfg, fld, val)

        var.trace_add("write", cb)
        self.vars[field] = var
        self.maps[field] = (i2d, d2i)
        self.opts[field] = [d for _i, d in options]

    def _build_vars(self) -> None:
        self.vars = {}
        self.maps = {}
        self.opts = {}
        ctype = self.cfg.controller_type
        in_opts = [(i, input_label(i, ctype)) for i in input_ids(ctype)]
        out_opts = [(i, key_label(i)) for i in OUTPUT_CHOICES]
        hk_opts = [(i, key_label(i)) for i in HOTKEY_CHOICES]
        drag_opts = [("hold", tr("mode_hold")), ("click", tr("mode_click"))]
        seq_opts = [("separate", tr("seq_separate")), ("combined", tr("seq_combined")),
                    ("hold_edit", tr("seq_hold_edit"))]
        for f in ("trigger_edit", "trigger_drag", "trigger_toggle"):
            self._choice_var(f, in_opts)
        for f in ("out_edit", "out_drag"):
            self._choice_var(f, out_opts)
        self._choice_var("hotkey", hk_opts)
        self._choice_var("drag_mode", drag_opts)
        self._choice_var("sequence_mode", seq_opts)

        bv = tk.BooleanVar(value=self.cfg.use_scancode)
        bv.trace_add("write", lambda *_a, var=bv: setattr(self.cfg, "use_scancode",
                                                          bool(var.get())))
        self.vars["use_scancode"] = bv

        for f in RANGES:
            dv = tk.DoubleVar(value=getattr(self.cfg, f))

            def cb(*_a, field=f, var=dv):
                try:
                    setattr(self.cfg, field, int(round(var.get())))
                except (tk.TclError, ValueError):
                    pass

            dv.trace_add("write", cb)
            self.vars[f] = dv

    def _cfg_to_ui(self) -> None:
        for f in ("trigger_edit", "trigger_drag", "trigger_toggle", "out_edit", "out_drag",
                  "drag_mode", "sequence_mode", "hotkey"):
            i2d = self.maps[f][0]
            val = i2d.get(getattr(self.cfg, f))
            if val is not None:
                self.vars[f].set(val)
        self.vars["use_scancode"].set(self.cfg.use_scancode)
        for f in RANGES:
            self.vars[f].set(getattr(self.cfg, f))
        self._update_marker()

    # ------------------------------------------------------------------ UI parts
    def _card(self, parent, title):
        card = ctk.CTkFrame(parent, fg_color=CARD, corner_radius=14,
                            border_width=1, border_color=CARD_BORDER)
        head = ctk.CTkFrame(card, fg_color="transparent")
        head.pack(fill="x", padx=18, pady=(14, 6))
        ctk.CTkFrame(head, width=4, height=16, fg_color=ACCENT, corner_radius=2).pack(
            side="left", padx=(0, 10))
        ctk.CTkLabel(head, text=title, font=self.f_card, text_color=ACCENT_SOFT).pack(side="left")
        body = ctk.CTkFrame(card, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=6, pady=(0, 12))
        return card, body

    def _option(self, parent, var, values, width=200):
        return ctk.CTkOptionMenu(
            parent, values=values, variable=var, width=width, height=30, font=self.f_body,
            fg_color=FIELD, button_color=ACCENT, button_hover_color=ACCENT_LIGHT,
            dropdown_fg_color=SURFACE, dropdown_hover_color=ACCENT,
            dropdown_text_color=TEXT, text_color=TEXT, dynamic_resizing=False, anchor="w")

    def _small_btn(self, parent, text, width=96):
        return ctk.CTkButton(
            parent, text=text, width=width, height=28, font=self.f_small,
            fg_color=FIELD, hover_color=ACCENT, border_width=1,
            border_color=ACCENT, text_color=ACCENT_SOFT)

    def _row_label(self, parent, row, text):
        lbl = ctk.CTkLabel(parent, text=text, font=self.f_body, text_color=TEXT,
                           anchor="w", width=175)
        lbl.grid(row=row, column=0, sticky="w", padx=(12, 8), pady=5)

    def _build_ui(self) -> None:
        # ---------------- header ----------------
        header = ctk.CTkFrame(self, fg_color=SURFACE, corner_radius=0, height=84)
        header.grid(row=0, column=0, sticky="ew")
        header.grid_propagate(False)
        header.grid_columnconfigure(1, weight=1)

        brand = ctk.CTkFrame(header, fg_color="transparent")
        brand.grid(row=0, column=0, padx=(24, 10), pady=10, sticky="w")
        line = ctk.CTkFrame(brand, fg_color="transparent")
        line.pack(anchor="w")
        ctk.CTkLabel(line, text="qfjw's Macro Maker", font=self.f_title,
                     text_color=TEXT).pack(side="left")
        ctk.CTkLabel(line, text=" V2 ", font=self.f_badge, text_color="white",
                     fg_color=ACCENT, corner_radius=8).pack(side="left", padx=(10, 0), pady=(4, 0))
        ctk.CTkLabel(brand, text=tr("subtitle"), font=self.f_small,
                     text_color=MUTED).pack(anchor="w")

        status = ctk.CTkFrame(header, fg_color=FIELD, corner_radius=20)
        status.grid(row=0, column=1, padx=10, pady=22)
        self.dot = ctk.CTkLabel(status, text="●", font=ctk.CTkFont(size=18), text_color=RED)
        self.dot.pack(side="left", padx=(14, 4), pady=4)
        self.status_lbl = ctk.CTkLabel(status, text=tr("no_controller"), font=self.f_body,
                                       text_color=TEXT)
        self.status_lbl.pack(side="left", padx=(0, 16))

        ctk.CTkButton(header, text="⚙  Setup", width=100, height=36, corner_radius=18,
                      font=self.f_body, fg_color=FIELD, hover_color=FIELD_HOVER,
                      border_width=1, border_color=CARD_BORDER, text_color=TEXT,
                      command=self._open_setup).grid(row=0, column=2, padx=(6, 6))

        self.toggle_btn = ctk.CTkButton(
            header, text="", width=220, height=46, corner_radius=23,
            font=ctk.CTkFont(family="Segoe UI", size=15, weight="bold"),
            command=lambda: self.engine.toggle("GUI"))
        self.toggle_btn.grid(row=0, column=3, padx=(6, 22), pady=16)

        ctk.CTkFrame(self, fg_color=ACCENT, height=3, corner_radius=0).grid(
            row=1, column=0, sticky="ew")

        # ---------------- main area ----------------
        main = ctk.CTkFrame(self, fg_color="transparent")
        main.grid(row=2, column=0, sticky="ew", padx=18, pady=(16, 8))
        main.grid_columnconfigure((0, 1), weight=1, uniform="cols")
        left = ctk.CTkFrame(main, fg_color="transparent")
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        right = ctk.CTkFrame(main, fg_color="transparent")
        right.grid(row=0, column=1, sticky="nsew", padx=(8, 0))

        self._build_input_card(left)
        self._build_timing_card(left)
        self._build_output_card(right)
        self._build_live_card(right)

        # ---------------- log ----------------
        logcard = ctk.CTkFrame(self, fg_color=CARD, corner_radius=14,
                               border_width=1, border_color=CARD_BORDER)
        logcard.grid(row=3, column=0, sticky="nsew", padx=18, pady=(0, 8))
        logcard.grid_columnconfigure(0, weight=1)
        logcard.grid_rowconfigure(1, weight=1)
        lh = ctk.CTkFrame(logcard, fg_color="transparent")
        lh.grid(row=0, column=0, sticky="ew", padx=18, pady=(12, 4))
        ctk.CTkFrame(lh, width=4, height=16, fg_color=ACCENT, corner_radius=2).pack(
            side="left", padx=(0, 10))
        ctk.CTkLabel(lh, text=tr("card_log"), font=self.f_card,
                     text_color=ACCENT_SOFT).pack(side="left")
        ctk.CTkButton(lh, text=tr("btn_clear"), width=100, height=26, font=self.f_small,
                      fg_color=FIELD, hover_color=FIELD_HOVER, text_color=TEXT,
                      command=self._clear_log).pack(side="right")
        ctk.CTkButton(lh, text=tr("btn_test"), width=140, height=26, font=self.f_small,
                      fg_color=ACCENT, hover_color=ACCENT_LIGHT, text_color="white",
                      command=self._test_run).pack(side="right", padx=8)
        self.log_box = ctk.CTkTextbox(
            logcard, fg_color="#0A0612", text_color="#CFC6E6", font=self.f_mono,
            corner_radius=10, border_width=1, border_color=CARD_BORDER, wrap="word", height=110)
        self.log_box.grid(row=1, column=0, sticky="nsew", padx=12, pady=(0, 12))
        tag_colors = {
            "ts": "#5E5478", "info": "#CFC6E6", "input": ACCENT_SOFT, "action": "#FF9CF2",
            "ok": GREEN, "warn": AMBER, "error": "#FF5252", "dim": "#7A6F96",
        }
        for tag, color in tag_colors.items():
            self.log_box.tag_config(tag, foreground=color)
        self.log_box.configure(state="disabled")

        # ---------------- profile bar ----------------
        bar = ctk.CTkFrame(self, fg_color=CARD, corner_radius=14,
                           border_width=1, border_color=CARD_BORDER)
        bar.grid(row=4, column=0, sticky="ew", padx=18, pady=(0, 16))
        ctk.CTkFrame(bar, width=4, height=16, fg_color=ACCENT, corner_radius=2).pack(
            side="left", padx=(18, 10), pady=12)
        ctk.CTkLabel(bar, text=tr("card_profile"), font=self.f_card,
                     text_color=ACCENT_SOFT).pack(side="left", padx=(0, 10))
        self.profile_lbl = ctk.CTkLabel(bar, text=self.profile_name, font=self.f_body,
                                        text_color=MUTED)
        self.profile_lbl.pack(side="left", padx=(0, 12))
        buttons = (
            (tr("btn_load"), self._load_profile),
            (tr("btn_save"), self._save_profile),
            (tr("btn_preset"), self._preset_fortnite),
            (tr("btn_reset"), self._reset_defaults),
        )
        for text, cmd in buttons:
            ctk.CTkButton(bar, text=text, width=125, height=30, font=self.f_body,
                          fg_color=FIELD, hover_color=ACCENT, border_width=1,
                          border_color=CARD_BORDER, text_color=TEXT,
                          command=cmd).pack(side="left", padx=3, pady=10)
        admin = is_admin()
        ctk.CTkLabel(bar, text=tr("admin_yes") if admin else tr("admin_no"),
                     font=self.f_small, text_color=GREEN if admin else AMBER).pack(
            side="right", padx=16)
        if not admin:
            ctk.CTkButton(bar, text=tr("btn_admin"), width=160, height=30, font=self.f_small,
                          fg_color="#33270A", hover_color="#54420F", text_color=AMBER,
                          command=self._admin_restart).pack(side="right", padx=4)

    def _build_input_card(self, parent) -> None:
        card, body = self._card(parent, tr("card_input"))
        card.pack(fill="x", pady=(0, 14))
        rows = [
            ("lbl_edit_trigger", "trigger_edit"),
            ("lbl_drag_trigger", "trigger_drag"),
            ("lbl_toggle", "trigger_toggle"),
        ]
        for i, (lk, field) in enumerate(rows):
            self._row_label(body, i, tr(lk))
            menu = self._option(body, self.vars[field], self.opts[field])
            menu.grid(row=i, column=1, pady=5, sticky="w")
            btn = self._small_btn(body, tr("btn_capture"))
            btn.configure(command=lambda f=field, b=btn: self._toggle_ctrl_capture(f, b))
            btn.grid(row=i, column=2, padx=8, pady=5)

    def _build_output_card(self, parent) -> None:
        card, body = self._card(parent, tr("card_output"))
        card.pack(fill="x", pady=(0, 14))
        rows = (("lbl_edit_key", "out_edit"), ("lbl_drag_key", "out_drag"))
        for i, (lk, field) in enumerate(rows):
            self._row_label(body, i, tr(lk))
            menu = self._option(body, self.vars[field], self.opts[field])
            menu.grid(row=i, column=1, pady=5, sticky="w")
            btn = self._small_btn(body, tr("btn_capture_kb"))
            btn.configure(command=lambda f=field, b=btn: self._toggle_kb_capture(f, b))
            btn.grid(row=i, column=2, padx=8, pady=5)

        def seg(row, label_key, field, width):
            self._row_label(body, row, tr(label_key))
            s = ctk.CTkSegmentedButton(
                body, values=self.opts[field], variable=self.vars[field], font=self.f_body,
                selected_color=ACCENT, selected_hover_color=ACCENT_LIGHT,
                unselected_color=FIELD, unselected_hover_color=FIELD_HOVER,
                fg_color=FIELD, text_color=TEXT, width=width)
            s.grid(row=row, column=1, columnspan=2, pady=5, sticky="w")

        seg(2, "lbl_drag_mode", "drag_mode", 220)
        seg(3, "lbl_sequence", "sequence_mode", 300)

        self._row_label(body, 4, tr("lbl_hotkey"))
        hk_menu = self._option(body, self.vars["hotkey"], self.opts["hotkey"])
        hk_menu.grid(row=4, column=1, pady=5, sticky="w")
        hb = self._small_btn(body, tr("btn_capture_kb"))
        hb.configure(command=lambda b=hb: self._toggle_kb_capture("hotkey", b))
        hb.grid(row=4, column=2, padx=8, pady=5)

        sw = ctk.CTkSwitch(
            body, text=tr("scancode_switch"), font=self.f_small,
            variable=self.vars["use_scancode"], progress_color=ACCENT,
            button_color=ACCENT_SOFT, button_hover_color="white", text_color=TEXT)
        sw.grid(row=5, column=0, columnspan=3, sticky="w", padx=14, pady=(10, 2))

        hint = ctk.CTkLabel(body, justify="left", font=self.f_small, text_color=MUTED,
                            anchor="w", text=tr("seq_hint"))
        hint.grid(row=6, column=0, columnspan=3, sticky="w", padx=14, pady=(2, 4))

    def _slider_row(self, parent, title, field, unit):
        lo, hi = RANGES[field]
        frame = ctk.CTkFrame(parent, fg_color="transparent")
        frame.pack(fill="x", padx=12, pady=(4, 6))
        top = ctk.CTkFrame(frame, fg_color="transparent")
        top.pack(fill="x")
        ctk.CTkLabel(top, text=title, font=self.f_body, text_color=TEXT).pack(side="left")
        val = ctk.CTkLabel(top, text="", font=self.f_card, text_color=ACCENT_SOFT)
        val.pack(side="right")
        var = self.vars[field]

        def upd(*_a):
            try:
                val.configure(text="%d %s" % (int(round(var.get())), unit))
            except tk.TclError:
                pass
            if field == "threshold":
                self._update_marker()

        var.trace_add("write", upd)
        slider = ctk.CTkSlider(
            frame, from_=lo, to=hi, number_of_steps=hi - lo, variable=var, height=16,
            progress_color=ACCENT, button_color=ACCENT_SOFT, button_hover_color="white",
            fg_color="#2C2149")
        slider.pack(fill="x", pady=(4, 0))
        upd()

    def _build_timing_card(self, parent) -> None:
        card, body = self._card(parent, tr("card_timing"))
        card.pack(fill="x")
        self._slider_row(body, tr("sl_threshold"), "threshold", "%")
        self._slider_row(body, tr("sl_delay"), "delay_edit_drag", "ms")
        self._slider_row(body, tr("sl_hold"), "hold_ms", "ms")
        self._slider_row(body, tr("sl_cooldown"), "cooldown_ms", "ms")

    def _build_live_card(self, parent) -> None:
        card, body = self._card(parent, tr("card_live"))
        card.pack(fill="both", expand=True)
        top = ctk.CTkFrame(body, fg_color="transparent")
        top.pack(fill="x", padx=12, pady=(4, 0))
        ctk.CTkLabel(top, text=tr("live_title"), font=self.f_body,
                     text_color=TEXT).pack(side="left")
        self.pct_lbl = ctk.CTkLabel(top, text="0 %", font=self.f_card, text_color=ACCENT_SOFT)
        self.pct_lbl.pack(side="right")

        self.bar_box = ctk.CTkFrame(body, fg_color="transparent", height=22)
        self.bar_box.pack(fill="x", padx=12, pady=(4, 6))
        self.bar_box.pack_propagate(False)
        self.pbar = ctk.CTkProgressBar(self.bar_box, height=12, progress_color=ACCENT,
                                       fg_color="#2C2149")
        self.pbar.pack(fill="x", pady=5)
        self.pbar.set(0)
        self.marker = ctk.CTkFrame(self.bar_box, width=3, fg_color="white", corner_radius=0)
        self._update_marker()
        ctk.CTkLabel(body, text=tr("live_marker"), font=self.f_small,
                     text_color=MUTED).pack(anchor="w", padx=12)

        leds = ctk.CTkFrame(body, fg_color="transparent")
        leds.pack(fill="x", padx=12, pady=(10, 4))
        self.led_edit = ctk.CTkLabel(leds, text=tr("led_edit"), font=self.f_body,
                                     text_color="#463A66")
        self.led_edit.pack(side="left", padx=(0, 24))
        self.led_drag = ctk.CTkLabel(leds, text=tr("led_drag"), font=self.f_body,
                                     text_color="#463A66")
        self.led_drag.pack(side="left")

    def _update_marker(self) -> None:
        if not hasattr(self, "marker"):
            return
        try:
            thr = float(self.vars["threshold"].get()) / 100.0
            self.marker.place(relx=thr, rely=0.0, relheight=1.0, anchor="n")
            self.marker.lift()
        except (tk.TclError, ValueError, KeyError):
            return

    # ------------------------------------------------------------------ styles/status
    def _style_toggle(self, on: bool) -> None:
        if not self._main_ready:
            return
        if on:
            self.toggle_btn.configure(text=tr("macro_on"), fg_color=ACCENT,
                                      hover_color=ACCENT_LIGHT, text_color="white",
                                      border_width=0)
        else:
            self.toggle_btn.configure(text=tr("macro_off"), fg_color="#1B1230",
                                      hover_color="#271A45", text_color="#FF6B81",
                                      border_width=2, border_color=RED)

    def _apply_status(self) -> None:
        if not self._main_ready:
            return
        self.dot.configure(text_color=GREEN if self.connected else RED)
        if self.connected:
            self.status_lbl.configure(text=tr("connected", self.ctrl_name[:32]))
        else:
            self.status_lbl.configure(text=tr("no_controller"))

    # ------------------------------------------------------------------ log
    def log(self, text: str, level: str = "info") -> None:
        ts = datetime.now().strftime("%H:%M:%S.%f")[:-3]
        self._log_hist.append((ts, text, level))
        if self._main_ready:
            self._write_log(ts, text, level)

    def _write_log(self, ts: str, text: str, level: str) -> None:
        tb = self.log_box
        tb.configure(state="normal")
        tb.insert("end", "[%s] " % ts, "ts")
        tb.insert("end", text + "\n", level)
        total = int(tb.index("end-1c").split(".")[0])
        if total > 400:
            tb.delete("1.0", "%d.0" % (total - 400))
        tb.see("end")
        tb.configure(state="disabled")

    def _clear_log(self) -> None:
        self._log_hist.clear()
        self.log_box.configure(state="normal")
        self.log_box.delete("1.0", "end")
        self.log_box.configure(state="disabled")

    # ------------------------------------------------------------------ queue polling
    def _poll(self) -> None:
        try:
            while True:
                msg = self.ui_q.get_nowait()
                try:
                    self._handle(msg)
                except tk.TclError:
                    pass
        except queue.Empty:
            pass
        self.after(30, self._poll)

    def _handle(self, msg: tuple) -> None:
        kind = msg[0]
        if kind == "log":
            self.log(msg[1], msg[2])
        elif kind == "controller":
            self.connected = bool(msg[1])
            self.ctrl_name = msg[2] if self.connected else ""
            self._apply_status()
            if not self.connected:
                self._end_ctrl_capture(cancel=True)
        elif kind == "enabled":
            self._style_toggle(msg[1])
            src = " (%s)" % msg[2] if msg[2] else ""
            if msg[1]:
                self.log(tr("macro_activated", src), "ok")
            else:
                self.log(tr("macro_deactivated", src), "warn")
        elif kind == "live":
            if not self._main_ready:
                return
            _, v, e_on, d_on = msg
            self.pbar.set(v)
            self.pct_lbl.configure(text="%d %%" % int(v * 100))
            if d_on != self._bar_active:
                self._bar_active = d_on
                self.pbar.configure(progress_color=MAGENTA if d_on else ACCENT)
            self.led_edit.configure(text_color=ACCENT_SOFT if e_on else "#463A66")
            self.led_drag.configure(text_color=MAGENTA if d_on else "#463A66")
        elif kind == "captured":
            if self._ctrl_capture and self._ctrl_capture[0] == msg[1]:
                field, cid = msg[1], msg[2]
                i2d = self.maps[field][0]
                if cid in i2d:
                    self.vars[field].set(i2d[cid])
                    self.log(tr("captured_input", i2d[cid]), "ok")
                self._end_ctrl_capture(cancel=False)
        elif kind == "capture_end":
            if self._ctrl_capture and self._ctrl_capture[0] == msg[1]:
                self.log(tr("capture_timeout"), "warn")
                self._end_ctrl_capture(cancel=False)

    # ------------------------------------------------------------------ capture: controller
    def _toggle_ctrl_capture(self, field: str, btn) -> None:
        if self._ctrl_capture and self._ctrl_capture[0] == field:
            self._end_ctrl_capture(cancel=True)
            return
        if not self.connected:
            self.log(tr("capture_no_ctrl"), "warn")
            return
        self._end_ctrl_capture(cancel=True)
        self._end_kb_capture()
        self._ctrl_capture = (field, btn)
        btn.configure(text=tr("btn_press_btn"), fg_color=ACCENT, text_color="white")
        self.engine.request_capture(field)

    def _end_ctrl_capture(self, cancel: bool) -> None:
        if self._ctrl_capture:
            btn = self._ctrl_capture[1]
            try:
                btn.configure(text=tr("btn_capture"), fg_color=FIELD, text_color=ACCENT_SOFT)
            except tk.TclError:
                pass
            if cancel:
                self.engine.cancel_capture()
            self._ctrl_capture = None

    # ------------------------------------------------------------------ capture: keyboard
    def _toggle_kb_capture(self, field: str, btn) -> None:
        if self._kb_capture and self._kb_capture[0] == field:
            self._end_kb_capture()
            return
        self._end_kb_capture()
        self._end_ctrl_capture(cancel=True)
        self._kb_capture = (field, btn)
        btn.configure(text=tr("btn_press_key"), fg_color=ACCENT, text_color="white")
        self.after(8000, lambda b=btn: self._kb_timeout(b))

    def _kb_timeout(self, btn) -> None:
        if self._kb_capture and self._kb_capture[1] is btn:
            self.log(tr("capture_timeout"), "warn")
            self._end_kb_capture()

    def _end_kb_capture(self) -> None:
        if self._kb_capture:
            try:
                self._kb_capture[1].configure(text=tr("btn_capture_kb"), fg_color=FIELD,
                                              text_color=ACCENT_SOFT)
            except tk.TclError:
                pass
            self._kb_capture = None

    @staticmethod
    def _event_to_key_id(event):
        if event.keysym in KEYSYM_MAP:
            return KEYSYM_MAP[event.keysym]
        return VK_TO_ID.get(event.keycode)  # layout independent (e.g. Cyrillic keyboards)

    def _on_keypress(self, event):
        if not self._kb_capture:
            return None
        field = self._kb_capture[0]
        kid = self._event_to_key_id(event)
        i2d = self.maps.get(field, ({}, {}))[0]
        if kid is None or kid not in i2d:
            self.log(tr("key_unsupported", event.keysym), "warn")
            return "break"
        self.vars[field].set(i2d[kid])
        self.log(tr("captured_key", i2d[kid]), "ok")
        self._end_kb_capture()
        return "break"

    # ------------------------------------------------------------------ test run
    def _test_run(self) -> None:
        self.log(tr("test_wait"), "warn")

        def run():
            self.log(tr("test_send"), "action")
            if self.cfg.sequence_mode == "separate":
                self.out.submit("edit")
            self.out.submit("drag_press")
            self.after(max(500, self.cfg.hold_ms * 5), lambda: self.out.submit("drag_release"))

        self.after(3000, run)

    # ------------------------------------------------------------------ profiles
    def _set_profile_name(self, name: str) -> None:
        self.profile_name = name
        self.profile_lbl.configure(text=name)

    def _load_profile(self) -> None:
        PROFILE_DIR.mkdir(parents=True, exist_ok=True)
        path = filedialog.askopenfilename(
            title=tr("dlg_load"), initialdir=str(PROFILE_DIR),
            filetypes=[(tr("ft_json"), "*.json"), (tr("ft_all"), "*.*")])
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8") as fh:
                new = Config.from_dict(json.load(fh))
        except (OSError, ValueError, TypeError, AttributeError) as exc:
            messagebox.showerror(APP_NAME, tr("err_load", exc))
            return
        self.cfg.update_from(new, app=False)
        self.cfg.validate()
        self._cfg_to_ui()
        self._set_profile_name(Path(path).name)
        self.log(tr("profile_loaded", Path(path).name), "ok")

    def _save_profile(self) -> None:
        PROFILE_DIR.mkdir(parents=True, exist_ok=True)
        path = filedialog.asksaveasfilename(
            title=tr("dlg_save"), initialdir=str(PROFILE_DIR),
            defaultextension=".json", initialfile="my_profile.json",
            filetypes=[(tr("ft_json"), "*.json")])
        if not path:
            return
        try:
            self.cfg.validate().save(Path(path), app=False)
        except OSError as exc:
            messagebox.showerror(APP_NAME, tr("err_save", exc))
            return
        self._set_profile_name(Path(path).name)
        self.log(tr("profile_saved", Path(path).name), "ok")

    def _preset_fortnite(self) -> None:
        preset = Config(
            trigger_edit="NONE", trigger_drag="L3", trigger_toggle="NONE",
            out_edit="F", out_drag="MOUSE_LEFT", drag_mode="hold",
            sequence_mode="hold_edit", threshold=50, delay_edit_drag=100,
            hold_ms=60, cooldown_ms=100, hotkey="F8", use_scancode=True)
        self.cfg.update_from(preset, app=False)
        self.cfg.validate()
        self._cfg_to_ui()
        self._set_profile_name("Fortnite (L3)")
        self.log(tr("preset_loaded"), "ok")

    def _reset_defaults(self) -> None:
        self.cfg.update_from(Config(), app=False)
        self.cfg.validate()
        self._cfg_to_ui()
        self._set_profile_name("Default")
        self.log(tr("defaults_restored"), "info")

    def _admin_restart(self) -> None:
        if relaunch_as_admin():
            self._on_close()
        else:
            self.log(tr("admin_fail"), "error")

    # ------------------------------------------------------------------ shutdown
    def _on_close(self) -> None:
        try:
            self.engine.set_enabled(False)
            self.engine.stop()
            self.out.shutdown()
            self.cfg.validate().save(SETTINGS_FILE)
        except Exception:  # noqa: BLE001
            pass
        self.destroy()


# =============================================================================
def main() -> None:
    try:
        ctypes.windll.winmm.timeBeginPeriod(1)  # more precise sleeps (1 ms)
    except Exception:  # noqa: BLE001
        pass
    app = App()
    try:
        app.mainloop()
    finally:
        try:
            ctypes.windll.winmm.timeEndPeriod(1)
        except Exception:  # noqa: BLE001
            pass


if __name__ == "__main__":
    main()