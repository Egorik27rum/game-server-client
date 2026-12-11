"""Qt Widgets stylesheet for the server workspace."""

STYLE = """
QMainWindow, QWidget#workspace, QDialog, QMenu { background: #14142a; }
QWidget { color: #eeedfa; font: 13px "Segoe UI"; }
QWidget#header, QWidget#consoleHeader, QWidget#editorToolbar { background: #14142a; }
QWidget#sidebar { background: #101126; border-right: 1px solid #343454; }
QWidget#consoleHeader, QWidget#consoleForm, QWidget#editorToolbar { border-bottom: 1px solid #343454; }
QWidget#statusBar, QPlainTextEdit#log, QWidget#consoleForm { background: #0d0e20; }
QWidget#editorPanel, QTextEdit#editor {
    background: qlineargradient(x1:0, y1:0, x2:0.72, y2:1, stop:0 #222443,
        stop:0.48 #171831, stop:1 #211c3a);
}
QLabel[muted="true"] { color: #b8b9d8; }
QLabel#title, QLabel#treeTitle, QLabel#consoleTitle { font-weight: 600; }
QLabel#conflict { color: #f3bc61; }
QWidget#conflictBar { background: #252744; }
QWidget#statusBar QLabel { font-size: 11px; }
QPlainTextEdit, QTextEdit { border: 0; selection-background-color: #3e3a69; font: 14px "Consolas"; }
QDialog QPlainTextEdit { background: #16172e; border: 1px solid #343454; color: #eeedfa; }
QTableWidget#shortcutTable { background: #16172e; border: 1px solid #343454; gridline-color: #343454; }
QTableWidget#shortcutTable QHeaderView::section {
    background: #252744; color: #eeedfa; border: 0;
    border-bottom: 1px solid #343454; padding: 5px 8px; font-weight: 600;
}
QDialog QListWidget, QDialog QScrollArea, QDialog QScrollArea QWidget {
    background: #16172e; border: 0;
}
QDialog QListWidget::item { padding: 5px 8px; }
QDialog QListWidget::item:selected { background: #393663; }
QDialog QScrollArea QPushButton { background: #252744; border: 1px solid #343454; }
QDialog QScrollArea QPushButton:hover { background: #34365c; }
QPlainTextEdit#log { font: 12px "Consolas"; color: #b8b9d8; }
QTreeWidget { background: #101126; border: 0; outline: 0; color: #b8b9d8; }
QTreeWidget::item { height: 32px; border-radius: 5px; }
QTreeWidget::item:selected { background: #282847; color: #eeedfa; }
QLineEdit { background: #0d0e20; border: 1px solid #343454; border-radius: 4px; padding: 5px 8px; }
QWidget#assistantPanel {
    background: qlineargradient(x1:0, y1:0, x2:0.72, y2:1, stop:0 #24264a,
        stop:0.48 #171831, stop:1 #221e40);
}
QWidget#assistantComposer { background: rgba(37, 39, 68, 189); border: 1px solid #343454; border-radius: 9px; }
QPlainTextEdit#assistantInput {
    background: transparent; border: 0; color: #eeedfa; font: 13px "Segoe UI";
}
QScrollArea#assistantTranscript, QWidget#transcriptViewport, QWidget#transcriptPane {
    background: transparent; border: 0;
}
QScrollArea#workspaceScroll { border: 0; background: transparent; }
QLabel#transcriptMessage {
    padding: 5px 8px; border: 0; color: #d0d0e9;
}
QLabel#transcriptMessage[messageRole="user"] {
    background: #252744; border-radius: 6px; color: #d0d0e9;
}
QLabel#transcriptMessage[messageRole="tool"] { color: #b8b9d8; }
QPushButton#traceHeader, QPushButton#traceStepHeader {
    text-align: left; background: transparent; border: 0;
    border-radius: 4px; padding: 3px 6px; color: #a1a1c6;
}
QPushButton#traceHeader:hover, QPushButton#traceStepHeader:hover {
    background: #252744; color: #d0d0e9;
}
QPushButton#traceHeader:focus, QPushButton#traceStepHeader:focus { color: #aaa8ff; }
QWidget#traceTimeline { border-left: 1px solid #343454; }
QWidget#traceConsole { background: #131428; border: 1px solid #343454; border-radius: 7px; }
QWidget#assistantPanel QPlainTextEdit#traceOutput {
    background: #131428; border: 0; color: #eeedfa; font: 12px "Consolas"; padding: 0;
}
QLabel#traceEvent, QLabel#traceEnvironment, QLabel#traceFooter { color: #b8b9d8; font-size: 11px; }
QLabel#traceEvent { padding-left: 7px; }
QLabel#traceEnvironment { color: #aaa8ff; font-weight: 600; }
QLabel#traceFooter[traceState="done"] { color: #a6e2bf; }
QLabel#traceFooter[traceState="error"] { color: #f487a0; }
QLabel#traceFooter[traceState="running"] { color: #aaa8ff; }
QPlainTextEdit#assistantInput { padding: 2px 3px; }
QWidget#assistantPanel QListWidget {
    background: #16172f; border: 1px solid #343454; border-radius: 6px; outline: 0;
}
QWidget#assistantPanel QListWidget::item { padding: 6px 5px; }
QWidget#assistantPanel QListWidget::item:selected { background: #34365c; color: #eeedfa; }
QWidget#assistantPanel QPlainTextEdit[readOnly="true"] {
    background: #131428; border: 1px solid #343454; border-radius: 6px;
    color: #eeedfa; padding: 6px;
}
QComboBox { background: #252744; border: 1px solid #343454; border-radius: 5px; padding: 5px 8px; }
QComboBox QAbstractItemView { background: #252744; color: #eeedfa; selection-background-color: #3e3a69; }
QLineEdit:focus { border-color: #8179bc; }
QTextEdit#commandLine { background: #0d0e20; border: 1px solid #343454;
    border-radius: 4px; padding: 6px 8px; }
QTextEdit#commandLine:focus { border-color: #8179bc; }
QPushButton, QToolButton { background: #252744; border: 1px solid #343454; border-radius: 5px; padding: 5px 10px; }
QPushButton:hover, QToolButton:hover { background: #34365c; }
QPushButton:disabled { color: #b8b9d8; }
QPushButton#send { background: #aaa8ff; color: #15132b; border: 0; font-weight: 600; }
QPushButton#send:hover { background: #cbc4ff; }
QPushButton#send:disabled { background: #252744; color: #a1a1c6; }
QPushButton[flat="true"], QToolButton[flat="true"] { background: transparent; border: 0; color: #b8b9d8; }
QPushButton[flat="true"]:hover, QToolButton[flat="true"]:hover { background: #252744; }
QWidget#consoleHeader QPushButton { padding: 5px 5px; }
QTabBar::tab { background: #121329; color: #b8b9d8; border: 0; border-top: 2px solid #121329;
    border-bottom: 1px solid #343454; min-width: 155px; padding: 10px 12px; }
QTabBar::tab:selected { background: #222443; color: #eeedfa; border-top-color: #d0b1fa; }
QTabBar::base { border: 0; background: #343454; }
QPushButton#closeTab { padding: 0 2px; min-width: 14px; }
QTabWidget::pane { border: 0; }
QMenu::item { padding: 6px 24px; }
QMenu::item:selected { background: #34365c; }
QSplitter::handle { background: #343454; }
QScrollBar:vertical {
    background: #12132a;
    border: 0;
    margin: 0;
    width: 9px;
}
QScrollBar::handle:vertical {
    background: #595681;
    border-radius: 3px;
    margin: 1px 2px;
    min-height: 28px;
}
QScrollBar::handle:vertical:hover { background: #7873a8; }
QScrollBar::handle:vertical:pressed { background: #948bc5; }
QScrollBar::handle:vertical:disabled { background: #383653; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; border: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
QScrollBar:horizontal {
    background: #12132a;
    border: 0;
    margin: 0;
    height: 9px;
}
QScrollBar::handle:horizontal {
    background: #595681;
    border-radius: 3px;
    margin: 2px 1px;
    min-width: 28px;
}
QScrollBar::handle:horizontal:hover { background: #7873a8; }
QScrollBar::handle:horizontal:pressed { background: #948bc5; }
QScrollBar::handle:horizontal:disabled { background: #383653; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; border: 0; }
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal { background: transparent; }
QAbstractScrollArea::corner { background: #12132a; }
"""
