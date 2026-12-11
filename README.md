# Game Server Client

Windows-клиент для Minecraft и Project Zomboid. Общий мастер открывается ярлыком Game Server Client Setup. В каждом мастере кнопка «Выбрать игру» открывает отдельное окно выбора. Обычный ярлык запускает последний выбранный режим. Каждый режим использует свой совместимый профиль.

Исходные версии: Minecraft Server Client 987093c и Project Zomboid Server Client fd2c1e6. Адаптации находятся в modes. Setup включает OpenSSH. Выпуски исходных приложений устанавливаются отдельно от общей сборки.

Для разработки установите зависимости из modes/zomboid/requirements-qt.txt и PyInstaller. Запуск из корня: python game_server_client.py --setup. Для сборки передайте build.ps1 пути к ISCC.exe и распакованному OpenSSH-Win64.
