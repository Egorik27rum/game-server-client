# Project Zomboid Server Client

Клиент PySide6 для управления выделенным сервером Project Zomboid Build 42 по OpenSSH. SSH и игровой адрес настраиваются отдельно. SFTP открывает каталог `~/Zomboid/Server` пользователя Termux, включая `<имя>.ini` и `<имя>_SandboxVars.lua`.

## Запуск клиента

В Windows скачайте `ProjectZomboidServerClient-Setup-x64.exe` из [последнего стабильного выпуска](https://github.com/Egorik27rum/pz-server-client/releases/latest). Setup включает Qt, Python и OpenSSH. Откройте клиент либо мастер настройки через меню «Пуск». Профиль хранится в `%LOCALAPPDATA%\ProjectZomboidServerClient\server.json`.

Для запуска из исходников:

```powershell
python -m pip install -r requirements-qt.txt
python client_qt.py --demo
python client_qt.py --demo-conflict
python client_qt.py --setup
```

Можно передать SSH-алиас напрямую командой `python client_qt.py pz-termux`. При таком запуске скрипт ищется в `~/pz-server/serverctl.sh`. Мастер позволяет указать другой абсолютный путь и сохраняет профиль отдельно.

## Подготовка Termux ARM64

Для уже установленного сервера положите контроллер в фактический каталог сборки. Например, если файлы находятся в `~/pzserver`, а лаунчер — в `~/start-pz.sh`, создайте в `~/pzserver` файл `start.sh` с содержимым `exec "$HOME/start-pz.sh" "$@"`. В мастере укажите абсолютный путь к `~/pzserver`. Если сервер запущен через отдельную сессию tmux, сначала завершите его командой `quit` в прежней консоли, затем запустите из клиента. На Termux контроллер запрашивает wake lock перед запуском.

Подготовьте установленный сервер Build 42 с нативной ARM64 JVM и подходящими библиотеками для **той же сборки**, что и JAR. Сборка клиента игры также должна совпадать. Для NoSteam передайте `-nosteam` серверу и каждому игровому клиенту. Источник по ARM64 и ограничениям нативных библиотек — [zomboid-server-native-arm64](https://github.com/nikiiiii-ii/zomboid-server-native-arm64).

1. Установите в Termux `openssh bash tmux util-linux coreutils`, настройте авторизацию ключом и запустите `sshd`.
2. В каталог сервера положите `serverctl.sh` и собственный `start.sh`. Скрипт запуска должен оставаться в foreground и передавать stdin серверу. Используйте `exec` при запуске JVM. Сохраните стандартный путь данных `~/Zomboid`, не передавая альтернативный `-cachedir`. Один раз запустите сервер для создания файлов конфигурации и завершите его командой `quit`.
3. Настройте алиас в локальном `~/.ssh/config`. Порт SSH в мастере можно оставить в режиме «Из OpenSSH».

```sshconfig
Host pz-termux
    HostName 192.168.1.50
    User u0_a123
    Port 8022
    IdentityFile ~/.ssh/id_ed25519
```

4. Подключитесь командой `ssh pz-termux` и сверьте отпечаток ключа Termux. В мастере укажите алиас, абсолютный каталог, содержащий `serverctl.sh`, и игровой адрес, например `192.168.1.50:16261`.

«Сохранить мир» отправляет `save`. «Остановить» отправляет `quit` и ждёт завершения процесса. При тайм-ауте клиент оставляет процесс работать. Журнал читается из `~/Zomboid/server-console.txt`. Статус запущенной сессии показывает наличие процесса в tmux, а готовность к входу видна в журнале.

В NoSteam моды устанавливаются вручную на сервере и у игроков, с одинаковыми версиями и зависимостями. Разместите серверные моды в `~/Zomboid/mods` и укажите их идентификаторы в `Mods=` в INI. Сверяйте формат и идентификаторы с документацией конкретной сборки мода.

## Проверки

```powershell
$env:QT_QPA_PLATFORM = 'offscreen'
python -m unittest discover -s tests
```

Тесты жизненного цикла `serverctl.sh` выполняются на POSIX с Bash и `flock`. Обновления клиента настроены на стабильные релизы отдельного репозитория `Egorik27rum/pz-server-client`.
