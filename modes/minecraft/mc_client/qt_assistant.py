"""Assistant panel in the existing Qt editor area."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import os
from queue import Empty, SimpleQueue
import re
from threading import Event

from PySide6.QtCore import QIODevice, QSaveFile, QSettings, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QHBoxLayout, QInputDialog, QLabel,
    QLineEdit, QMessageBox, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget,
)

from agent_workspace import AgentWorkspaceMixin

from .assistant import CONFIGS, READ, WRITE, ask, file_query, permission, valid_model_id, validate
from .sftp_files import TextFile
from .assistant_install import install_jar
from .modrinth_install import install_plan, install_request
from .curseforge_install import plan_catalog_install
from .assistant_web import DOWNLOAD_LIMIT, fetch, read_page, search_github, search_web, target
from execution_trace import Transcript
from .qt_assistant_skills import SkillSelection
from .qt_editor import paint_background_dots


class AssistantInput(QPlainTextEdit):
    submitted = Signal()

    def keyPressEvent(self, event):
        if (event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter)
                and event.modifiers() in (Qt.KeyboardModifier.NoModifier, Qt.KeyboardModifier.KeypadModifier)):
            self.submitted.emit()
        else:
            super().keyPressEvent(event)


class Assistant(AgentWorkspaceMixin, QWidget):
    configs = CONFIGS
    extra_commands = {
        "/install-mod": "Найти и установить мод из Modrinth или CurseForge",
        "/install-jar": "Установить локальный JAR в mods или plugins",
    }
    text_file = TextFile
    new_flag = staticmethod(Event)

    @staticmethod
    def validate_config(filename):
        validate("read", filename, "")

    def __init__(self, window):
        super().__init__(window)
        self.setObjectName("assistantPanel")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.window = window
        self.settings = QSettings("Minecraft Server Client", "Assistant")
        self.key = ""
        self.skills = SkillSelection(self.settings)
        self.download_path = None
        self.history = []
        self.curseforge_key = os.environ.get("CURSEFORGE_API_KEY", "")
        self.web_requests = set()
        self.research_sources = []
        self.dispatched_writes = set()
        self.turn_request = ""
        self.snapshots = {}
        self.scope = None
        self.job = None
        self.progress = SimpleQueue()
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="assistant")
        self.timer = QTimer(self, interval=80)
        self.timer.timeout.connect(self.poll)
        self.timer.start()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 8, 16, 12)
        top = QHBoxLayout()
        self.provider = QComboBox()
        self.provider.addItem("Codex CLI", "codex")
        self.provider.addItem("Claude Code", "claude")
        self.provider.addItem("OpenAI API", "api")
        previous = self.settings.value("provider", "codex")
        if previous in {"api", "app"}:
            self.settings.setValue("codexConnection", "api" if previous == "api" else "cli")
            self.settings.setValue("provider", "codex")
        self.provider.setCurrentIndex(1 if previous == "claude" else
                                      2 if self.settings.value("codexConnection") == "api" else 0)
        self.provider.currentIndexChanged.connect(self.provider_changed)
        top.addWidget(self.provider)
        settings = QPushButton("Настройки")
        settings.clicked.connect(self.configure)
        top.addWidget(settings)
        layout.addWidget(QLabel("Ассистент"))
        layout.addLayout(top)
        controls = QHBoxLayout()
        self.mode = QComboBox()
        for name, value in (("С подтверждением", "confirm"), ("Только чтение", "read-only"),
                            ("Полный доступ", "full")):
            self.mode.addItem(name, value)
        controls.addWidget(self.mode)
        controls.addStretch()
        curseforge = QPushButton("CurseForge")
        curseforge.setToolTip("Ключ CurseForge Core API для текущего запуска")
        curseforge.clicked.connect(self.configure_curseforge)
        controls.addWidget(curseforge)
        skills = QPushButton("Навыки")
        skills.clicked.connect(lambda: self.skills.edit(self))
        controls.addWidget(skills)
        layout.addLayout(controls)
        layout = self.setup_workspace(layout)
        self.update_model_label()
        self.transcript = Transcript()
        layout.addWidget(self.transcript, 1)
        self.operation = None
        self.setup_review(layout)
        composer = QWidget()
        composer.setObjectName("assistantComposer")
        group = QVBoxLayout(composer)
        group.setContentsMargins(10, 7, 10, 8)
        group.setSpacing(3)
        self.message = AssistantInput(placeholderText="Сообщение ассистенту Minecraft")
        self.message.setObjectName("assistantInput")
        self.message.setFixedHeight(45)
        self.message.setTabChangesFocus(True)
        self.message.submitted.connect(self.submit)
        group.addWidget(self.message)
        bottom = QHBoxLayout()
        bottom.addStretch()
        self.send = QPushButton("Отправить")
        self.send.setObjectName("send")
        self.send.clicked.connect(self.submit)
        bottom.addWidget(self.send)
        self.cancel = QPushButton("Отменить")
        self.cancel.clicked.connect(self.cancel_request)
        self.cancel.setEnabled(False)
        bottom.addWidget(self.cancel)
        self.setup_context(group, bottom)
        group.addLayout(bottom)
        layout.addWidget(composer)

    def user_web_url(self, url):
        for item in reversed(self.history):
            if item["role"] == "user":
                links = re.findall(r"""https://[^\s<>"']+""", item["content"])
                return any(url in (link, link.rstrip(".,;:!?)]}")) for link in links)
        return False

    def start_download(self, url, flag):
        path, _ = QFileDialog.getSaveFileName(self, "Скачать файл (до 8 МиБ)", "download")
        if (not path or flag.is_set() or self.scope != self.current_scope() or not self.isVisible()
                or permission(self.mode.currentData(), "web_download") == "deny"):
            return
        self.download_path = Path(path)
        self.start_operation("Скачивание", "web", command="download HTTPS")
        self.set_job(self.executor.submit(fetch, url, DOWNLOAD_LIMIT, flag), flag, "download")

    def start_web_read(self, url, flag):
        self.operation_source = url
        self.start_operation("Чтение публичной страницы", "web", command="read HTTPS")
        self.set_job(self.executor.submit(read_page, url, flag), flag, "web")

    def start_web_search(self, query, flag):
        self.start_operation("Поиск в интернете", "web", command="search")
        self.set_job(self.executor.submit(search_web, query, flag), flag, "search")

    def start_repository_search(self, query, flag):
        self.start_operation("Поиск репозиториев", "web", environment="GitLab" if query.lower().startswith("gitlab:") else "GitHub", command=query[:120])
        self.set_job(self.executor.submit(search_github, query, flag), flag, "search")

    def complete_download(self, data):
        path = self.download_path
        self.download_path = None
        if (path is None or not self.isVisible()
                or permission(self.mode.currentData(), "web_download") == "deny"):
            self.finish_operation("cancelled", "Файл не сохранён.")
            return
        output = QSaveFile(str(path))
        if (not output.open(QIODevice.OpenModeFlag.WriteOnly) or output.write(data) != len(data)
                or not output.commit()):
            self.finish_operation("error", "Не удалось сохранить файл.")
            return
        self.finish_operation("done", f"Сохранено байт · {len(data)}")

    def paintEvent(self, event):
        super().paintEvent(event)
        paint_background_dots(self, event.rect())

    def provider_changed(self):
        provider = self.provider.currentData()
        self.settings.setValue("provider", provider if provider != "api" else "codex")
        if provider != "claude":
            self.settings.setValue("codexConnection", "api" if provider == "api" else "cli")
        self.cancel_request()
        self.update_model_label()

    def update_model_label(self):
        value = self.model_selection(self.provider.currentData())
        self.model.setText(value[:23] + "…" if len(value) > 24 else value or "Модель по умолчанию")
        self.model.setToolTip(value)

    def model_selection(self, provider):
        key, default = {"codex": ("codexModel", ""), "api": ("model", "gpt-5-mini"),
                        "claude": ("claudeModel", "")}[provider]
        return self.settings.value(key, default)

    def model_field(self, provider, choices=()):
        field = QComboBox()
        field.setEditable(True)
        field.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        field.addItems(choices)
        field.setEditText(self.model_selection(provider))
        field.lineEdit().setPlaceholderText(
            "По умолчанию · gpt-5-mini" if provider == "api" else "По умолчанию")
        field.setAccessibleName("Модель")
        return field

    def connection_buttons(self, dialog, layout, fields):
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok |
                                   QDialogButtonBox.StandardButton.Cancel)

        def accept():
            if not all(valid_model_id(field.currentText().strip()) for field in fields):
                QMessageBox.warning(dialog, "Модель", "Введите корректный идентификатор модели.")
                return
            dialog.accept()

        buttons.accepted.connect(accept)
        buttons.rejected.connect(dialog.reject)
        layout.addRow(buttons)

    def configure_claude(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Подключение Claude Code")
        layout = QFormLayout(dialog)
        model = self.model_field("claude", ("sonnet", "opus", "haiku"))
        layout.addRow("Модель", model)
        layout.addRow(QLabel("Выполните вход в Claude Code в терминале."))
        self.connection_buttons(dialog, layout, (model,))
        if dialog.exec():
            selected = model.currentText().strip()
            if selected != self.model_selection("claude"):
                self.reset()
                self.settings.setValue("claudeModel", selected)
                self.update_model_label()

    def configure(self):
        if self.provider.currentData() == "claude":
            self.configure_claude()
            return
        dialog = QDialog(self)
        dialog.setWindowTitle("Подключение Codex")
        layout = QFormLayout(dialog)
        connection = QComboBox()
        connection.addItem("Установленный Codex", "cli")
        connection.addItem("OpenAI API · ключ", "api")
        previous = self.settings.value("codexConnection", "cli")
        connection.setCurrentIndex(1 if previous == "api" else 0)
        layout.addRow("Способ подключения", connection)
        cli_fields = QWidget(dialog)
        cli_layout = QFormLayout(cli_fields)
        executable = QLineEdit(self.settings.value("codexExecutable", ""))
        executable.setPlaceholderText("Автоматический поиск Codex")
        browse = QPushButton("Обзор…")

        def choose_executable():
            path, _ = QFileDialog.getOpenFileName(dialog, "Исполняемый файл Codex")
            if path:
                executable.setText(path)

        browse.clicked.connect(choose_executable)
        cli_layout.addRow(executable, browse)
        cli_model = self.model_field("codex", ("gpt-6.2-sol", "gpt-6.2-astra"))
        cli_layout.addRow("Модель", cli_model)
        cli_note = QLabel("В Windows используется также Codex из установленного приложения.")
        cli_layout.addRow(cli_note)
        layout.addRow(cli_fields)
        api_fields = QWidget(dialog)
        api_layout = QFormLayout(api_fields)
        model = self.model_field("api", ("gpt-5-mini",))
        key = QLineEdit(self.key, echoMode=QLineEdit.EchoMode.Password)
        api_layout.addRow("Модель", model)
        api_layout.addRow("Ключ (до закрытия клиента)", key)
        layout.addRow(api_fields)

        def update_fields():
            uses_api = connection.currentData() == "api"
            cli_fields.setVisible(not uses_api)
            api_fields.setVisible(uses_api)

        connection.currentIndexChanged.connect(update_fields)
        update_fields()
        self.connection_buttons(dialog, layout, (cli_model, model))
        if dialog.exec():
            selected = connection.currentData()
            path = executable.text().strip()
            new_model = model.currentText().strip()
            new_cli_model = cli_model.currentText().strip()
            new_key = key.text().strip()
            if (selected != previous or path != self.settings.value("codexExecutable", "")
                    or new_model != self.model_selection("api")
                    or new_cli_model != self.model_selection("codex") or new_key != self.key):
                self.reset()
            self.key = new_key
            self.settings.setValue("codexConnection", selected)
            self.settings.setValue("codexExecutable", path)
            self.settings.setValue("model", new_model)
            self.settings.setValue("codexModel", new_cli_model)
        self.provider.setCurrentIndex(2 if self.settings.value("codexConnection") == "api" else 0)
        self.update_model_label()

    def current_scope(self):
        window = self.window
        connection = window.connection
        return connection, getattr(connection, "session", None), getattr(window.files, "files", None)

    def reset(self):
        self.cancel_request()
        if self.job:
            self.job[1].set()
        self.history.clear()
        self.web_requests.clear()
        self.research_sources.clear()
        self.dispatched_writes.clear()
        self.turn_request = ""
        self.snapshots.clear()
        self.transcript.clear()
        self.trace = None
        self.pending_reply = ""
        self.operation = None
        self.download_path = None
        self.change = None
        self.review.hide()
        self.clear_context()

    def post(self, role, content, *, preview=None):
        if self.key:
            content = content.replace(self.key, "[скрыто]")
        self.history.append({"role": role, "content": content})
        self.history = self.history[-12:]
        title = {"user": "Вы", "assistant": "Ассистент", "tool": "Клиент"}[role]
        visible = content if preview is None else preview
        if self.key:
            visible = visible.replace(self.key, "[скрыто]")
        if role == "tool" and self.trace is not None:
            if preview is None:
                self.trace.add_status(visible)
            return
        self.transcript.append(f"{title} · {visible}", role)
        self.record_message(role, visible)

    def submit(self):
        message = self.message.toPlainText().strip()
        if self.job or not message:
            return
        if self.scope != self.current_scope():
            self.reset()
            self.scope = self.current_scope()
        self.sync_threads()
        if self.thread is None:
            self.new_thread()
        self.web_requests.clear()
        self.research_sources.clear()
        self.dispatched_writes.clear()
        self.turn_request = message.replace(self.key, "[скрыто]") if self.key else message
        self.steps = 0
        self.post("user", message)
        self.message.clear()
        flag = Event()
        if self.slash(message, flag):
            if not self.job:
                self.finish_turn()
            return
        if self.window.demo:
            self.post("tool", "Демонстрационный профиль. Используйте команды и пример diff.")
            return
        command, _, target = message.partition(" ")
        if command == "/install-jar":
            self.import_addon(target.strip() or "mods", flag)
            return
        mod = install_request(message)
        if mod is not None:
            self.plan_mod_install(mod, flag)
            return
        if self.context:
            label, body = self.context
            if self.key:
                body = body.replace(self.key, "[скрыто]")
            self.history.append({"role": "tool", "content": f"Прикреплённый контекст {label}:\n{body}"})
            self.clear_context()
        self.ask_provider(flag)

    def ask_provider(self, flag):
        if flag.is_set() or self.scope != self.current_scope() or not self.isVisible():
            return
        if self.steps >= 22:
            self.post("tool", "Достигнут предел операций для одного запроса.")
            return
        self.steps += 1
        provider = self.provider.currentData()
        skills = self.skills.instructions()
        self.start_operation("Рассуждение", "request", environment=self.provider.currentText())
        history = self.history[-10:]
        if self.turn_request and not any(item["role"] == "user" and item["content"] == self.turn_request
                                         for item in history):
            history.insert(0, {"role": "user", "content": self.turn_request})
        if self.research_sources:
            history.append({"role": "tool", "content": "Public sources already read: " + ", ".join(self.research_sources)})
        if len(self.web_requests) >= 14:
            history.append({"role": "tool", "content": "Web budget exhausted. Answer from available sources."})
        progress = SimpleQueue()
        self.progress = progress

        def update(stage):
            if getattr(update, "stage", None) != stage:
                update.stage = stage
                progress.put(stage)

        future = self.executor.submit(ask, provider, self.key,
                                      self.model_selection(provider),
                                      history, flag,
                                      codex_path=self.settings.value("codexExecutable", ""), skills=skills,
                                      effort=self.reasoning.currentData(), progress=update)
        self.set_job(future, flag, "provider")

    def configure_curseforge(self):
        value, accepted = QInputDialog.getText(self, "CurseForge", "Ключ CurseForge Core API",
                                                QLineEdit.EchoMode.Password, self.curseforge_key)
        if accepted:
            self.curseforge_key = value.strip()

    def plan_mod_install(self, query, flag):
        scope = self.scope
        if not query:
            self.post("tool", "Укажите название мода или ссылку Modrinth или CurseForge после /install-mod.")
            return
        if not scope or scope[2] is None or self.mode.currentData() == "read-only":
            self.post("tool", "Для установки нужен файловый профиль с разрешением на запись.")
            return
        live = self.window.output.toPlainText()[-32000:]
        self.start_operation("Подбор совместимых модов", "web", environment="Каталог модов", command=query[:150])
        self.set_job(self.executor.submit(plan_catalog_install, scope[2], query, live, flag, self.curseforge_key), flag, "modrinth-plan")

    def confirm_mod_plan(self, plan, flag):
        self.finish_operation("done", plan.summary())
        scope = self.scope
        mode = self.mode.currentData()
        if mode == "read-only":
            self.post("tool", "Для установки включите запись.")
            return
        if mode == "confirm" and not self.confirm_action("Установить моды", plan.source, plan.summary()):
            self.post("tool", "Установка отменена.")
            return
        if (scope != self.current_scope() or flag.is_set() or not self.isVisible()
                or mode != self.mode.currentData()):
            self.post("tool", "Профиль или доступ изменились. Повторите запрос.")
            return
        live = self.window.output.toPlainText()[-32000:]
        self.start_operation("Загрузка модов и зависимостей", "file", command="mods/")
        self.set_job(self.executor.submit(install_plan, scope[2], plan, live, flag), flag, "modrinth-install")

    def import_addon(self, target, flag):
        scope = self.scope
        if target not in {"mods", "plugins"}:
            self.post("tool", "Выберите /install-jar mods или /install-jar plugins.")
            return
        if (self.window.demo or not scope or scope[2] is None
                or self.mode.currentData() == "read-only"):
            self.post("tool", "Для установки нужен файловый профиль с разрешением на запись.")
            return
        source, _ = QFileDialog.getOpenFileName(self, "Выберите JAR для установки", filter="JAR (*.jar)")
        if not source or scope != self.current_scope() or flag.is_set() or not self.isVisible():
            return
        mode = self.mode.currentData()
        if mode == "read-only" or (mode == "confirm" and not self.confirm_action(
                "Установить JAR", target, Path(source).name)):
            return
        if scope != self.current_scope() or mode != self.mode.currentData() or not self.isVisible():
            return
        self.start_operation("Установка Minecraft JAR", "file", command=f"{target}/{Path(source).name}")
        self.set_job(self.executor.submit(install_jar, scope[2], source, target, flag), flag, "addon-install")

    @staticmethod
    def profile_log(files):
        return file_query(files, "logfile", "")

    def set_job(self, future, flag, kind):
        self.job = (future, flag, kind)
        self.send.setEnabled(False)
        self.update_review()
        self.cancel.setEnabled(kind in {"provider", "web", "search", "download", "modrinth-plan"})

    def cancel_request(self):
        if self.job and self.job[2] in {"provider", "web", "search", "download", "modrinth-plan"} and not self.job[1].is_set():
            future, flag, _ = self.job
            flag.set()
            future.cancel()
            self.download_path = None
            self.finish_operation("cancelled", "Отменено пользователем.")
            self.pending_reply = ""
            self.post("tool", "Запрос отменён.")
            self.finish_turn()

    def poll(self):
        if self.scope != self.current_scope():
            self.reset()
            self.scope = self.current_scope()
            self.sync_threads()
            self.replay_thread()
            self.message.clear()
        if self.job and self.job[2] == "provider" and not self.job[1].is_set():
            try:
                while True:
                    stage = self.progress.get_nowait()
                    if len(self.progress_states) < 12:
                        self.progress_states.append(stage)
                    if self.operation is not None:
                        self.operation.finish("running", "\n".join(self.progress_states))
                    if self.trace is not None:
                        self.trace.set_title(f"◌  {stage}")
            except Empty:
                pass
        if not self.job or not self.job[0].done():
            return
        future, flag, kind = self.job
        self.job = None
        self.send.setEnabled(True)
        self.update_review()
        self.cancel.setEnabled(False)
        if flag.is_set():
            return
        try:
            self.complete_job(future, flag, kind)
        finally:
            if self.job is None:
                self.finish_turn()

    def complete_job(self, future, flag, kind):
        try:
            result = future.result()
        except ValueError as error:
            if kind.startswith("modrinth-"):
                self.finish_operation("error", str(error))
                self.pending_reply = str(error)
                return
            self.finish_operation("error", "Операция завершилась ошибкой.")
            if kind == "download":
                self.download_path = None
            # Provider errors can contain credential material in exception details.
            if kind in {"web", "search", "download"}:
                self.post("tool", "Не удалось получить публичный HTTPS-ответ.")
                if kind != "download":
                    self.ask_provider(flag)
            elif kind == "provider" and type(error) is not ValueError:
                self.post("tool", "Провайдер вернул некорректный ответ.")
            else:
                self.post("tool", str(error))
            return
        except Exception as error:
            detail = "Операция завершилась ошибкой."
            if kind.startswith("remote") and isinstance(error, RuntimeError):
                detail = str(error)
            self.finish_operation("error", detail)
            if kind in {"web", "search", "download"}:
                self.download_path = None
                self.post("tool", "Не удалось получить публичный HTTPS-ответ.")
                if kind != "download":
                    self.ask_provider(flag)
                return
            if kind in {"patch", "rollback"} and type(error).__name__ == "VersionConflict":
                self.post("tool", "Файл изменился. Перечитайте конфигурацию.")
                return
            self.post("tool", "Ошибка запроса. Проверьте подключение, вход и настройки провайдера."
                      if kind == "provider" else "Операция сервера не выполнена.")
            return
        if kind == "web":
            host, body = result
            self.finish_operation("done", body)
            url = getattr(self, "operation_source", host)
            if url not in self.research_sources:
                self.research_sources.append(url)
            self.post("tool", f"Публичный источник {url}\n{body}", preview=f"Прочитан источник {host}.")
            self.ask_provider(flag)
        elif kind == "search":
            self.finish_operation("done", result)
            self.post("tool", result, preview="Результаты поиска получены.")
            self.ask_provider(flag)
        elif kind == "download":
            self.complete_download(result[2])
        elif kind == "provider":
            detail = f"Ответ получен · {len(result['reply'])} символов"
            if result["action"] != "none" and result["reply"].strip():
                detail += f"\nПояснение к действию: {result['reply']}"
            self.finish_operation("done", detail)
            if result["action"] in {"none", "save"} and result["reply"].strip():
                self.pending_reply = result["reply"]
            self.apply_result(result, flag, continue_provider=True)
        elif kind in {"patch", "rollback"}:
            snapshot, backup = result
            if self.change is not None:
                self.snapshots[self.change["name"]] = snapshot
                self.change["applied"] = snapshot if kind == "patch" else None
            self.update_review()
            outcome = f"Правка применена. Резервная копия · {backup}" if backup else "Правка откачена."
            self.finish_operation("done", outcome)
            self.post("tool", outcome)
        elif kind == "restore-config":
            self.prepare_restore(result)
        elif kind == "modrinth-plan":
            self.confirm_mod_plan(result, flag)
        elif kind in {"file-export", "addon-install", "modrinth-install"}:
            self.finish_operation("done", result)
            self.pending_reply = result
        elif kind in {"backup", "backup-follow"}:
            self.finish_operation("done", f"Создана копия · {result}")
            self.post("tool", f"Создана копия · {result}")
            if kind == "backup-follow":
                self.ask_provider(flag)
        else:
            argument, snapshot, output = result
            if snapshot is not None:
                self.snapshots[argument] = snapshot
            self.finish_operation("done", output or "Пустой вывод.")
            self.post("tool", output[-12000:], preview="Результат записан в карточку действия.")
            if kind in {"follow", "remote-follow"}:
                self.ask_provider(flag)

    def apply_result(self, result, flag, *, continue_provider=False):
        action, argument, content = (result[name] for name in ("action", "argument", "text"))
        if action == "none":
            return
        mode = self.mode.currentData()
        if action not in READ | WRITE:
            self.post("tool", "Неподдерживаемое действие.")
            return
        try:
            validate(action, argument, content)
        except ValueError as error:
            self.post("tool", str(error))
            return
        decision = permission(mode, action)
        if decision != "deny" and self.scope == self.current_scope() and not flag.is_set() and self.isVisible():
            if action == "install_jar":
                self.import_addon(argument, flag)
                return
            if self.admin_action(action, argument, flag, follow=continue_provider):
                return
        destructive = action in {"stop", "restart"} or (
            action == "command" and argument.partition(" ")[0] in {"kick", "ban", "pardon", "whitelist", "setworldspawn", "defaultgamemode", "worldborder"})
        if decision == "allow" and action in WRITE and (destructive or self.web_requests):
            decision = "confirm"
        if decision == "deny":
            self.post("tool", "Действие заблокировано правилами доступа.")
            return
        scope = self.scope
        if action in WRITE and (action, argument) in self.dispatched_writes:
            self.post("tool", "Это действие уже выполнено в текущем запросе.")
            return
        if action == "save":
            self.stage_change(argument, content)
            return
        if decision == "confirm":
            if self.trace is not None:
                self.trace.set_title("◌  Ожидание подтверждения")
                self.trace.add_status("◌ Ожидание подтверждения")
            if not self.confirm_action(action, argument, content):
                self.post("tool", "Пользователь отклонил действие.")
                return
        if (scope != self.current_scope() or flag.is_set() or not self.isVisible()
                or mode != self.mode.currentData()):
            return
        if action in {"web_read", "web_search", "repo_search"}:
            if len(self.web_requests) >= 14:
                self.post("tool", "Достигнут предел внешнего поиска. Ответьте по полученным источникам.")
                if continue_provider:
                    self.ask_provider(flag)
                return
            if (action, argument) in self.web_requests:
                self.post("tool", "Этот запрос уже выполнен. Выберите другой источник или ответьте по найденному.")
                if continue_provider:
                    self.ask_provider(flag)
                return
            if action == "web_read":
                try:
                    target(argument)
                except ValueError:
                    self.post("tool", "Для чтения нужен публичный HTTPS-адрес.")
                    return
            self.web_requests.add((action, argument))
            if action == "web_search":
                self.start_web_search(argument, flag)
            elif action == "repo_search":
                self.start_repository_search(argument, flag)
            else:
                self.start_web_read(argument, flag)
            return
        if action == "web_download":
            if self.user_web_url(argument):
                try:
                    target(argument)
                except ValueError:
                    self.post("tool", "Для скачивания нужен публичный HTTPS-адрес.")
                else:
                    self.start_download(argument, flag)
            else:
                self.post("tool", "Укажите точную ссылку для скачивания в сообщении.")
            return
        connection, session, files = scope
        labels = {"status": "Состояние сервера", "logs": "Журнал Minecraft", "read": "Чтение файла",
                  "list": "Список файлов", "save": "Сохранение файла", "command": f"/{argument.split(' ', 1)[0]}" if action == "command" else "Команда Minecraft",
                  "start": "Запуск сервера", "stop": "Остановка сервера", "restart": "Перезапуск сервера"}
        kind = "follow" if continue_provider else "tool"
        if action in {"search", "mods", "logfile"} and files is not None:
            self.start_operation({"search": "Поиск по конфигам", "mods": "Инвентаризация модов",
                                  "logfile": "Чтение журнала"}[action], "file",
                                 command=f"{action} {argument}".strip())
            self.set_job(self.executor.submit(self.query_files, files, action, argument), flag, kind)
        elif action == "logs" and (session is not None or files is not None or self.window.demo):
            self.start_operation(labels[action], "console")
            output = self.window.output.toPlainText()[-12000:]
            self.finish_operation("done", output or "Журнал пуст.")
            self.post("tool", output, preview="Журнал прочитан.")
            if continue_provider:
                self.ask_provider(flag)
        elif action in {"read", "list"} and files is not None:
            self.start_operation(labels[action], "file", command=f"{action} {argument}".strip())
            snapshot = self.snapshots.get(argument)
            self.set_job(self.executor.submit(self.file_action, files, action, argument, content,
                                              snapshot), flag, kind)
        elif session is not None and action in {"status", "command", "start", "stop", "restart"}:
            self.start_operation("Команда сервера" if action == "command" else labels[action], "console",
                                 command=argument if action == "command" else action)
            if action in WRITE:
                self.dispatched_writes.add((action, argument))
            self.set_job(self.executor.submit(self.remote_action, session, action, argument),
                         flag, "remote-follow" if kind == "follow" else "remote")
        elif connection is not None and session is None and hasattr(connection, "process") and action in {
            "status", "command", "start", "stop", "restart"
        }:
            if action == "status":
                self.start_operation(labels[action], "console")
                output = connection.process.state().name
                self.finish_operation("done", output)
                self.post("tool", output, preview="Состояние получено.")
                if continue_provider:
                    self.ask_provider(flag)
            else:
                button = self.window.send if action == "command" else self.window.server_buttons.get(action)
                if button and button.isEnabled():
                    self.start_operation("Команда сервера" if action == "command" else labels[action],
                                         "console", command=argument if action == "command" else action)
                    if action in WRITE:
                        self.dispatched_writes.add((action, argument))
                    connection.run(action, argument)
                    self.finish_operation("done", "Запрос передан локальному серверу.")
                    self.post("tool", "Запрос передан локальному серверу.")
                    if continue_provider:
                        self.ask_provider(flag)
                else:
                    self.post("tool", "Действие недоступно в текущем состоянии сервера.")
        else:
            self.post("tool", "Подключите профиль Minecraft.")

    def confirm_action(self, action, argument, content):
        dialog = QMessageBox(self)
        dialog.setWindowTitle("Подтвердите действие")
        dialog.setTextFormat(Qt.TextFormat.PlainText)
        dialog.setText(f"{action} {argument}"[:1100])
        if content:
            dialog.setDetailedText(content)
        dialog.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        dialog.setDefaultButton(QMessageBox.StandardButton.No)
        return dialog.exec() == QMessageBox.StandardButton.Yes

    @staticmethod
    def remote_action(session, action, argument):
        return "", None, session.send(action, argument if action == "command" else None, include_stderr=True)

    @staticmethod
    def query_files(files, action, argument):
        return "", None, file_query(files, action, argument)

    @staticmethod
    def file_action(files, action, argument, content, snapshot):
        if action == "list":
            return "", None, "\n".join(name + ("/" if folder else "")
                                       for name, folder in files.list("")[:200])
        if action == "read":
            snapshot, text = files.read(argument)
            if len(snapshot.data) > 65536:
                raise ValueError("Размер файла превышает 64 КиБ.")
            return argument, snapshot, text.text
        raise ValueError("Неподдерживаемая файловая операция.")

    def shutdown(self):
        self.cancel_request()
        self.executor.shutdown(wait=False, cancel_futures=True)
