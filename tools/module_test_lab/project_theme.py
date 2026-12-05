"""Light and dark Lab chrome with the existing analysis canvases."""
from __future__ import annotations
import re
from string import Template
from ui_design_tokens import DARK_UI_COLORS, DARK_UI_METRICS

SPACE_STYLE = Template('''
QMainWindow, QDialog, QWidget#projectHub { background: ${background}; }
QWidget#projectHubBody { background: ${background}; }
QWidget { color: ${foreground}; font-size: 13px; }
QLabel { color: ${foreground}; background: transparent; }
QLabel#moduleLabTitle { color: #ECF6FC; font-size: 24px; font-weight: 700; padding: 3px 0; }
QLabel#moduleLabSubtitle, QLabel#projectHint { color: #A9BED2; font-size: 12px; }
QLabel#projectHeading { color: #EDF6FD; font-size: 27px; font-weight: 700; }
QLabel#projectEyebrow { color: ${accent}; font-size: 11px; }
QLabel#projectEmpty { background: ${surface}; color: #A9BED2; border: 1px solid #304B65; padding: 12px; border-radius: 3px; }
QGroupBox { background: ${panel}; color: #DCEBF7; border: 1px solid #35506A;
 border-top: 2px solid #587D99; border-radius: ${group_radius}; margin-top: 14px; padding: 14px 10px 10px; font-weight: 600; }
QGroupBox::title { subcontrol-origin: margin; left: 12px; padding: 0 5px; color: #DCEBF7; }
QPushButton { background: ${button}; color: #E3EFF9; border: 1px solid #405C77;
 border-radius: ${button_radius}; padding: 8px 12px; min-height: ${button_min_height}; font-weight: 500; }
QPushButton:hover { background: #23425B; border-color: #80CDE0; }
QPushButton:pressed { background: #294F68; }
QPushButton:focus { border: 2px solid ${accent}; }
QPushButton[v13Role="primary"], QPushButton#projectCreate, QPushButton#projectOpen {
 background: ${accent}; color: #082332; border: 1px solid ${accent}; font-weight: 600; }
QPushButton[v13Role="success"] { background: #164F50; color: #E4F7F0; border: 1px solid #51978E; }
QPushButton[v13Role="danger"] { background: #442731; color: #FFD6DE; border: 1px solid #9C5D6A; }
QPushButton:disabled, QPushButton[v13Role="primary"]:disabled, QPushButton[v13Role="success"]:disabled,
QPushButton#projectCreate:disabled, QPushButton#projectOpen:disabled {
 background: #142234; color: #8296AA; border-color: #30455B; }
QLineEdit, QTextEdit, QPlainTextEdit, QComboBox, QSpinBox, QDoubleSpinBox {
 background: ${input}; color: #E6F0F9; border: 1px solid #45627D; border-radius: ${input_radius};
 padding: 6px 8px; selection-background-color: #315E79; selection-color: #FFFFFF; }
QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus, QComboBox:focus { border: 2px solid ${accent}; }
QComboBox QAbstractItemView { background: #102339; color: #E3EFF9; selection-background-color: #315E79; }
QComboBox::drop-down { border: none; width: 22px; }
QListWidget, QTableView, QTableWidget { background: ${surface}; alternate-background-color: #11233A;
 color: #E3EDF7; border: 1px solid #304B65; gridline-color: #29415A;
 selection-background-color: #315976; selection-color: #FFFFFF; }
QListWidget::item { padding: 13px 10px; border-bottom: 1px solid #293E54; }
QListWidget::item:selected { background: #24445E; color: #FFFFFF; }
/* File dialogs use QListView/QTreeView, rather than QListWidget. Keep both
   their viewports and text readable without recoloring analysis canvases. */
QFileDialog QAbstractItemView { background: ${surface}; alternate-background-color: #11233A;
 color: #E3EDF7; border: 1px solid #304B65;
 selection-background-color: #315976; selection-color: #FFFFFF; }
QFileDialog QAbstractItemView::item:selected { background: #315976; color: #FFFFFF; }
QTableWidget::item { padding: 4px; }
QHeaderView::section { background: #1B334D; color: #DDEDF8; padding: 7px; border: 1px solid #2B465F; font-weight: 600; }
QScrollArea { border: none; background: transparent; }
QTabWidget::pane { border: 1px solid #405C77; background: ${panel}; }
QTabBar::tab { background: ${button}; color: ${foreground}; border: 1px solid #405C77;
 padding: 6px 12px; }
QTabBar::tab:selected { background: #294A65; border-bottom: 2px solid ${accent}; }
QTabBar::tab:hover { background: #23425B; }
QTabBar::tab:disabled { color: #8296AA; }
QComboBox QAbstractItemView::item:selected { background: #315E79; color: #FFFFFF; }
QCheckBox:disabled, QMenu::item:disabled { color: #8296AA; }
QScrollBar:vertical { background: #0C1929; width: 13px; }
QScrollBar::handle:vertical { background: #46627C; min-height: 28px; border-radius: 4px; }
QScrollBar:horizontal { background: #0C1929; height: 13px; }
QScrollBar::handle:horizontal { background: #46627C; min-width: 28px; border-radius: 4px; }
QSplitter::handle { background: #2D465E; }
QMenuBar, QMenu, QMessageBox { background: #102035; color: #E5F0F8; }
QMenuBar::item:selected { background: #294A65; color: #FFFFFF; }
QMenu::item { padding: 8px 18px; }
QMenu::item:selected { background: #294A65; }
QStatusBar { background: #081522; color: #AECCDD; }
QLabel#v13ExperimentStatus { background: #102D43; color: #D4EAF9; border: 1px solid #3D6885; padding: 8px; border-radius: 3px; }
QToolTip { background: #203B54; color: #FFFFFF; border: 1px solid #80B4CA; padding: 5px; }
''').substitute({**DARK_UI_COLORS, **DARK_UI_METRICS})


def apply_space_theme(window, *, dark=True):
    from PySide6.QtWidgets import QWidget, QScrollArea
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QPalette, QColor
    from gui_theme_v13 import MAIN_STYLESHEET
    background, foreground, surface, button = (
        ('#07101D', '#DFEAF5', '#0B1829', '#162A40') if dark else
        ('#F5F8FD', '#182B49', '#FFFFFF', '#EAF1FA')
    )
    palette = window.palette()
    for role, color in ((QPalette.Window, background), (QPalette.WindowText, foreground),
                        (QPalette.Base, surface), (QPalette.Text, foreground),
                        (QPalette.Button, button), (QPalette.ButtonText, foreground)):
        palette.setColor(role, QColor(color))
    window.setPalette(palette)
    # Convert old inline QSS only. Existing QPainter plot colors remain intact.
    def foreground_match(match):
        color = match.group(1)
        mean = sum(int(color[i:i+2], 16) for i in (1, 3, 5)) / 765
        return 'color: #DDECF8' if mean < .65 else match.group(0)
    def background_match(match):
        color = match.group(2)
        mean = sum(int(color[i:i+2], 16) for i in (1, 3, 5)) / 765
        return match.group(1) + ': #11263B' if mean > .68 else match.group(0)
    sidebar = getattr(window, 'project_sidebar', None)

    def in_sidebar(widget):
        return sidebar is not None and (widget is sidebar or sidebar.isAncestorOf(widget))

    for widget in window.findChildren(QWidget):
        if in_sidebar(widget):
            continue
        css = widget.styleSheet()
        converted = widget.property('labDarkInlineStyle')
        if css == converted:
            css = widget.property('labOriginalInlineStyle') or ''
        if not css and converted is None:
            continue
        widget.setProperty('labOriginalInlineStyle', css)
        styled = css
        if dark:
            styled = re.sub(r'(?<![-\w])color\s*:\s*(#[0-9a-fA-F]{6})', foreground_match, styled)
            styled = re.sub(r'(background(?:-color)?)\s*:\s*(#[0-9a-fA-F]{6})', background_match, styled)
        widget.setProperty('labDarkInlineStyle', styled if dark else None)
        if widget.styleSheet() != styled:
            widget.setStyleSheet(styled)
    # QScrollArea sets autoFillBackground on its content widget. Styling only
    # the QMainWindow leaves that content using the platform's light palette.
    surfaces = []
    if window.centralWidget() is not None:
        surfaces.append(window.centralWidget())
    for area in window.findChildren(QScrollArea):
        if in_sidebar(area):
            continue
        surfaces.append(area.viewport())
        if area.widget() is not None:
            surfaces.append(area.widget())
    selectors = []
    seen = set()
    for surface in surfaces:
        if id(surface) in seen:
            continue
        seen.add(id(surface))
        if not surface.objectName():
            surface.setObjectName('projectSurface' + str(len(seen)))
        surface_palette = surface.palette()
        surface_palette.setColor(QPalette.Window, QColor(background))
        surface_palette.setColor(QPalette.Base, QColor(background))
        surface.setPalette(surface_palette)
        surface.setAutoFillBackground(True)
        surface.setAttribute(Qt.WA_StyledBackground, True)
        name = surface.objectName()
        if re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', name):
            selectors.append(f'QWidget#{name} {{ background: {background}; }}')
    light_dialogs = (
        'QDialog, QMenuBar, QMenu { background: #F5F8FD; color: #182B49; }'
        'QMenuBar::item:selected { background: #DCE9F8; color: #182B49; }'
        'QFileDialog QAbstractItemView { background: white; color: #182B49; }'
    )
    style = SPACE_STYLE if dark else MAIN_STYLESHEET + light_dialogs
    window.setStyleSheet(style + '\n' + '\n'.join(selectors))
