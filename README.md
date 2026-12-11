<h1 align="center">Game Server Client</h1>

<p align="center">Консоль, файлы и команды для серверов Minecraft и Project Zomboid в одном приложении.</p>

<p align="center">
  <a href="https://github.com/Egorik27rum/game-server-client/releases/latest"><strong>Скачать Setup</strong></a> ·
  <a href="#первый-запуск">Первый запуск</a> ·
  <a href="#ассистент">Ассистент</a> ·
  <a href="#обновление">Обновление</a>
</p>

## Скачать

В [последнем стабильном выпуске](https://github.com/Egorik27rum/game-server-client/releases/latest) скачайте **GameServerClient-Setup-x64.exe** для Windows 10/11 x64. Установщик для текущего пользователя включает Python, Qt и OpenSSH.

## Первый запуск

1. Откройте **Game Server Client** в меню «Пуск». При первом запуске открывается режим Minecraft.
2. Нажмите **«Выбрать игру»** в верхней панели. Каждый режим сохраняет свой профиль. Обычный ярлык запоминает последнюю игру.
3. Откройте настройки через **«Подключить»** в клиенте или ярлык **Game Server Client Setup**. Выберите сценарий и заполните поля сервера.

<p><img src="docs/screenshots/game-picker.png" alt="Окно выбора между Minecraft и Project Zomboid" width="300"></p>

Клиент показывает журнал, отправляет команды, сохраняет часто используемые команды и открывает конфигурацию в редакторе. Удалённые файлы доступны по SFTP. При изменении файла на сервере редактор предупреждает о конфликте перед сохранением.

<details open>
<summary><strong>Minecraft Server Client</strong></summary>

<p><img src="docs/screenshots/minecraft.png" alt="Minecraft в общем клиенте: дерево файлов, консоль и редактор server.properties" width="100%"></p>

### Локальный NeoForge

1. Установите Java 21 и проверьте её командой `java -version`.
2. В мастере выберите **«Локальный сервер»** и укажите пустой каталог. Нажмите **«Загрузить версии»** и выберите NeoForge 21.1 для Minecraft 1.21.1.
3. Прочитайте [Minecraft EULA](https://www.minecraft.net/eula), отметьте согласие и нажмите **«Установить NeoForge»**.
4. Нажмите **«Запустить»**. После строки `Done` подключитесь из игры с той же сборкой по адресу `localhost:25565`. Для подключения по сети используйте адрес компьютера и TCP-порт сервера.

<p><img src="docs/screenshots/minecraft-setup-local.png" alt="Мастер локального NeoForge" width="710"></p>

### Удалённый Minecraft по SSH/SFTP

1. Подготовьте Minecraft-сервер с Java 21, Bash, tmux и OpenSSH Server с включённым SFTP.
2. Положите [контроллер Minecraft](modes/minecraft/serverctl.sh) в каталог сервера. Для NeoForge создайте рядом `start.sh` со строкой `exec bash ./run.sh "$@"`.
3. Настройте ключ и проверьте вход через OpenSSH. В мастере укажите алиас или `пользователь@хост`, SSH-порт, абсолютный каталог сервера из `pwd` и игровой адрес. Нажмите **«Проверить SSH/SFTP и сохранить»**.
4. Используйте консоль и редактор для работы с сервером. Кнопка **«Остановить»** завершает сервер штатной командой с сохранением мира.

<p><img src="docs/screenshots/minecraft-setup-ssh.png" alt="Поля удалённого подключения Minecraft" width="710"></p>

Подробности о [подготовке Termux](modes/minecraft/README.md#подготовка-termux) и [подключении по USB](modes/minecraft/README.md#подключение-через-usb) есть в документации режима Minecraft.

</details>

<details open>
<summary><strong>Project Zomboid Server Client</strong></summary>

<p><img src="docs/screenshots/zomboid.png" alt="Project Zomboid в общем клиенте: журнал, консоль и редактор servertest.ini" width="100%"></p>

### Dedicated Server Build 42 по SSH/SFTP

1. Подготовьте выделенный сервер Build 42 на Linux или [нативный сервер Termux ARM64](https://github.com/nikiiiii-ii/zomboid-server-native-arm64). На хосте нужны OpenSSH Server с SFTP, Bash, tmux и `flock`. Игровые файлы и Java устанавливаются на сервере.
2. Положите [контроллер Project Zomboid](modes/zomboid/serverctl.sh) в каталог сборки. Рядом создайте `start.sh`, который запускает сервер в foreground через `exec` и передаёт серверу стандартный ввод. Для установки с лаунчером в домашнем каталоге используйте `exec "$HOME/start-pz.sh" "$@"`. Оставьте стандартный каталог данных `~/Zomboid`.
3. Выберите сценарий **Termux ARM64** или **Удалённый · Linux**. Укажите алиас или `пользователь@хост`, SSH-порт, абсолютный каталог из `pwd` и игровой адрес, например `192.168.1.50:16261`. При использовании алиаса SSH-порт и ключ могут браться из настроек OpenSSH.
4. Нажмите **«Проверить SSH/SFTP и сохранить»**, запустите сервер и дождитесь `SERVER STARTED`. Версии игры и сервера должны совпадать. Если сервер использует NoSteam, передайте `-nosteam` и игровому клиенту.

<p><img src="docs/screenshots/zomboid-setup-ssh.png" alt="Мастер Project Zomboid для подключения Termux ARM64" width="710"></p>

В дереве файлов доступны INI и `SandboxVars.lua` из `~/Zomboid/Server`. Клиент показывает `~/Zomboid/server-console.txt`. Команды **«Сохранить мир»** и **«Остановить»** отправляют `save` и `quit`. Для NoSteam моды устанавливаются вручную на сервере и у игроков. [Подробности настройки режима PZ](modes/zomboid/README.md)

</details>

## Ассистент

Сверните консоль и закройте вкладки редактора, чтобы открыть панель ассистента. В настройках можно выбрать авторизованный Codex CLI, OpenAI API или Claude Code. Ассистент работает с конфигурацией и журналом текущего режима. Окно **«Навыки»** позволяет подключить локальные инструкции.

<details>
<summary>Ассистент в Minecraft и Project Zomboid</summary>

<p><img src="modes/minecraft/docs/screenshots/assistant.png" alt="Ассистент Minecraft с примером поиска документации NeoForge" width="100%"></p>
<p><img src="docs/screenshots/zomboid-assistant.png" alt="Ассистент Project Zomboid в сине-фиолетовой палитре" width="100%"></p>

</details>

## Обновление

В верхней панели любой игры нажмите **«Проверить обновления»**. Клиент проверяет [стабильный выпуск Game Server Client](https://github.com/Egorik27rum/game-server-client/releases/latest), сверяет SHA-256 установщика и предлагает установить обновление. Для перехода с версии 0.2.0 скачайте новый Setup вручную. Настройки игр сохраняются при переустановке.

<details>
<summary>Деморежим, запуск из исходников и сборка</summary>

Примеры запуска деморежимов из каталога установленного клиента:

```powershell
.\GameServerClient.exe --game minecraft --demo
.\GameServerClient.exe --game zomboid --demo
```

Запуск из исходников:

```powershell
python -m pip install -r modes/zomboid/requirements-qt.txt
python game_server_client.py
```

Для сборки установите PyInstaller и запустите `build.ps1` с путями к `ISCC.exe` и распакованному OpenSSH-Win64. Исходные режимы находятся в `modes/minecraft` и `modes/zomboid`.

</details>
