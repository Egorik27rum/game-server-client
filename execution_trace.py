"""Qt conversation rows and the per-turn execution accordion."""

import re
from time import monotonic

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt
from PySide6.QtWidgets import (
    QLabel, QPlainTextEdit, QPushButton, QScrollArea, QSizePolicy, QVBoxLayout, QWidget,
)

STATUS = {
    "running": ("◌", "Выполняется"),
    "done": ("✓", "Успех"),
    "error": ("✕", "Ошибка"),
    "cancelled": ("–", "Отменено"),
}
SECRET_LINE = re.compile(
    r"(?im)^(\s*[\w.\-]*(?:password|passwd|secret|token|api[_-]?key)[\w.\-]*\s*[:=]\s*).+$"
)


def trace_output(text):
    text = SECRET_LINE.sub(r"\1[скрыто]", text)
    limit = 256 * 1024
    return text if len(text) <= limit else text[:limit] + "\n… вывод ограничен 262 144 символами"


def text_label(text, name):
    label = QLabel(text)
    label.setObjectName(name)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(True)
    label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    return label


class DisclosureButton(QPushButton):
    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.click()
        else:
            super().keyPressEvent(event)


class Disclosure(QWidget):
    def __init__(self, *, summary=False):
        super().__init__()
        self.setObjectName("traceSummary" if summary else "traceStep")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        self.header = DisclosureButton()
        self.header.setObjectName("traceHeader" if summary else "traceStepHeader")
        self.header.setCheckable(True)
        self.header.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        outer.addWidget(self.header)

        self.body = QWidget()
        if summary:
            self.body.setObjectName("traceTimeline")
            self.body.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.body.setMaximumHeight(0)
        self.body.hide()
        outer.addWidget(self.body)
        self.contents = QVBoxLayout(self.body)
        self.contents.setContentsMargins(12, 4, 0, 5)
        self.contents.setSpacing(5)
        self.animation = QPropertyAnimation(self.body, b"maximumHeight", self)
        self.animation.setDuration(170)
        self.animation.setEasingCurve(QEasingCurve.Type.InOutCubic)
        self.animation.finished.connect(self.resize_to_content)
        self.header.toggled.connect(self.toggle)
        self.title = ""

    def set_title(self, title):
        self.title = title
        self.header.setText(title + ("  ⌄" if self.header.isChecked() else "  ›"))
        self.header.setToolTip(title)

    def toggle(self, opened):
        self.set_title(self.title)
        height = self.body.height() if self.body.isVisible() else 0
        self.animation.stop()
        self.body.show()
        self.contents.activate()
        self.animation.setStartValue(height)
        self.animation.setEndValue(self.contents.sizeHint().height() if opened else 0)
        self.animation.start()

    def resize_to_content(self):
        opened = self.header.isChecked()
        self.body.setVisible(opened)
        self.body.setMaximumHeight(16777215 if opened else 0)


class TraceStep(Disclosure):
    def __init__(self, title, *, category, environment="", command=""):
        super().__init__()
        self.name = title
        self.category = category
        self.environment = environment
        self.state = "running"
        self.card = QWidget()
        self.card.setObjectName("traceConsole")
        self.contents.addWidget(self.card)
        layout = QVBoxLayout(self.card)
        layout.setContentsMargins(8, 5, 8, 5)
        layout.setSpacing(3)
        if environment:
            layout.addWidget(text_label(environment, "traceEnvironment"))
        self.output = QPlainTextEdit(readOnly=True, undoRedoEnabled=False)
        self.output.setObjectName("traceOutput")
        self.output.setAccessibleName("Вывод шага")
        self.output.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        layout.addWidget(self.output)
        self.footer = text_label("", "traceFooter")
        self.footer.setAlignment(Qt.AlignmentFlag.AlignRight)
        layout.addWidget(self.footer)
        self.command = command
        self.finish("running", "Операция запущена.")

    def finish(self, state, detail):
        self.state = state
        self.detail = detail
        icon, status = STATUS[state]
        self.set_title(f"{icon}  {self.name}")
        body = f"$ {self.command}\n{detail}" if self.command else detail
        self.output.setPlainText(body)
        self.output.setFixedHeight(min(118, 14 + self.output.fontMetrics().lineSpacing()
                                       * max(2, self.output.blockCount())))
        self.footer.setText(f"{icon} {status}")
        self.footer.setProperty("traceState", state)
        self.footer.style().unpolish(self.footer)
        self.footer.style().polish(self.footer)


class ExecutionTrace(Disclosure):
    def __init__(self):
        super().__init__(summary=True)
        self.steps = []
        self.rows = []
        self.started = monotonic()
        self.set_title("◌  Выполняю запрос")

    def add_step(self, name, category, environment="", command=""):
        step = TraceStep(name, category=category, environment=environment, command=command)
        self.steps.append(step)
        self.rows.append(step)
        self.contents.addWidget(step)
        self.set_title(f"◌  {name}")
        return step

    def add_status(self, text):
        row = text_label(text, "traceEvent")
        self.rows.append(row)
        self.contents.addWidget(row)

    def complete(self, *, elapsed=None, expand=False):
        elapsed = max(0, round(monotonic() - self.started)) if elapsed is None else elapsed
        count = sum(step.category != "request" for step in self.steps)
        failed = any(step.state == "error" for step in self.steps)
        cancelled = any(step.state == "cancelled" for step in self.steps)
        icon = "✕" if failed else "–" if cancelled else "✓"
        summary = "Есть ошибки" if failed else "Запрос отменён" if cancelled else "Запрос обработан"
        tools = f"  •  Инструменты: {count}" if count else ""
        self.set_title(f"{icon}  {summary} за {elapsed} с{tools}")
        self.header.setChecked(expand)


class Transcript(QScrollArea):
    def __init__(self):
        super().__init__()
        self.setObjectName("assistantTranscript")
        self.viewport().setObjectName("transcriptViewport")
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        pane = QWidget()
        pane.setObjectName("transcriptPane")
        self.setWidget(pane)
        self.rows = QVBoxLayout(pane)
        self.rows.setContentsMargins(2, 4, 5, 4)
        self.rows.setSpacing(8)
        self.rows.addStretch()
        self.follow = True
        scrollbar = self.verticalScrollBar()
        scrollbar.rangeChanged.connect(lambda _minimum, maximum:
                                       scrollbar.setValue(maximum) if self.follow else None)
        scrollbar.valueChanged.connect(lambda value: self.scrolled(value))

    def scrolled(self, value):
        self.follow = value >= self.verticalScrollBar().maximum() - 3

    def append(self, text, role):
        row = text_label(text, "transcriptMessage")
        row.setProperty("messageRole", role)
        self.add_row(row)

    def add_row(self, row):
        self.rows.insertWidget(self.rows.count() - 1, row)
        if self.rows.count() > 97:
            self.rows.takeAt(0).widget().deleteLater()

    def clear(self):
        while self.rows.count() > 1:
            row = self.rows.takeAt(0).widget()
            row.hide()
            row.deleteLater()
        self.follow = True

    def toPlainText(self):
        return "\n".join(row.text() for i in range(self.rows.count() - 1)
                         if isinstance(row := self.rows.itemAt(i).widget(), QLabel))
