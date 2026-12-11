# Game Server Client

Windows-клиент для Minecraft и Project Zomboid. Кнопка «Выбрать игру» в верхней панели обоих клиентов открывает отдельное окно и переключает рабочий клиент. Обычный ярлык запускает последний выбранный режим (при первом запуске — Minecraft). Ярлык Setup открывает настройки текущего режима. Каждый режим использует свой совместимый профиль.

Исходные версии: Minecraft Server Client 987093c и Project Zomboid Server Client 5241973. Адаптации находятся в modes. Setup включает OpenSSH. Выпуски исходных приложений устанавливаются отдельно от общей сборки.

Для разработки установите зависимости из modes/zomboid/requirements-qt.txt и PyInstaller. Запуск из корня: python game_server_client.py. Для сборки передайте build.ps1 пути к ISCC.exe и распакованному OpenSSH-Win64.
