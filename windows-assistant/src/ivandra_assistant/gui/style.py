"""Estilo moderno y minimalista (oscuro, alto contraste, objetivos grandes)."""

ACCENT = "#7C9CFF"
OK = "#3DDC97"
WARN = "#FFB547"
DANGER = "#FF6B6B"
MUTED = "#8A93A6"

QSS = f"""
* {{ font-family: "Segoe UI", "Inter", "Helvetica Neue", Arial, sans-serif; font-size: 15px; color: #E8ECF4; }}
QMainWindow, QWidget#root {{ background: #0F1218; }}
QLabel#title {{ font-size: 22px; font-weight: 600; }}
QLabel#subtitle {{ color: {MUTED}; }}
QLabel#h2 {{ font-size: 18px; font-weight: 600; }}
QLabel#muted {{ color: {MUTED}; }}
QLabel#step {{ color: {MUTED}; padding: 6px 12px; border-radius: 14px; }}
QLabel#step[active="true"] {{ color: #0F1218; background: {ACCENT}; font-weight: 600; }}
QLabel#step[done="true"] {{ color: {OK}; }}
QFrame#card {{ background: #171B24; border: 1px solid #232938; border-radius: 16px; }}
QFrame#banner {{ background: #1C2130; border-radius: 12px; }}
QFrame#warnHigh {{ background: #3A1F22; border: 1px solid {DANGER}; border-radius: 12px; }}
QFrame#warnMid {{ background: #3A3020; border: 1px solid {WARN}; border-radius: 12px; }}
QPushButton {{ background: #232938; border: none; border-radius: 12px; padding: 12px 20px; }}
QPushButton:hover {{ background: #2C3446; }}
QPushButton:focus {{ outline: none; border: 2px solid {ACCENT}; }}
QPushButton:disabled {{ color: #59617A; background: #1A1F2A; }}
QPushButton#primary {{ background: {ACCENT}; color: #0F1218; font-weight: 600; }}
QPushButton#primary:hover {{ background: #95B0FF; }}
QPushButton#primary:disabled {{ background: #2B3550; color: #6C7899; }}
QPushButton#ghost {{ background: transparent; color: {MUTED}; }}
QPushButton#drop {{ background: #171B24; border: 2px dashed #34405A; border-radius: 20px; padding: 48px; font-size: 18px; }}
QPushButton#drop:hover {{ border-color: {ACCENT}; }}
QLabel#pill {{ border-radius: 14px; padding: 8px 16px; font-weight: 600; background: #2A3040; color: #C9D1E3; }}
QLabel#pill[state="MANUAL_REPORTED_NO_MACHINE_ACK"] {{ background: #3A3020; color: {WARN}; }}
QLabel#pill[state="ACK_INVALID"], QLabel#pill[state="VERIFIED_REJECTED"] {{ background: #3A1F22; color: {DANGER}; }}
QLabel#pill[state="VERIFIED_ACCEPTED"], QLabel#pill[state="VERIFIED_ALREADY_ACCEPTED"] {{ background: #173328; color: {OK}; }}
QLabel#error {{ color: {DANGER}; }}
QLabel[error="true"] {{ color: {DANGER}; }}
QLabel#tv {{ background: #050608; border: 10px solid #1E2330; border-radius: 10px; }}
QLabel#code {{ font-family: "Cascadia Mono", "Consolas", monospace; font-size: 26px; letter-spacing: 2px; }}
QCheckBox {{ spacing: 10px; }}
QListWidget {{ background: #171B24; border: 1px solid #232938; border-radius: 12px; padding: 6px; }}
QListWidget::item {{ padding: 8px; border-radius: 8px; }}
QListWidget::item:selected {{ background: #2B3550; }}
"""

# Colores de estado: definidos en QSS por la propiedad «state» de QLabel#pill.
STATE_COLORS = {
    "IMPORT_PENDING_ACK": "#C9D1E3",
    "MANUAL_REPORTED_NO_MACHINE_ACK": WARN,
    "ACK_INVALID": DANGER,
    "VERIFIED_REJECTED": DANGER,
    "VERIFIED_ACCEPTED": OK,
    "VERIFIED_ALREADY_ACCEPTED": OK,
}
