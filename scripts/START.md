# BLOODY SKY 0.1.1

CLI и MCP для переноса целочисленных функций на Blood. Распакуйте весь архив, включая скрытый каталог `.tools`, в папку с правами на запись. Python и Blood 0.0.28 уже внутри. Для нативных тестов требуется установленный компилятор C.

| Платформа | Требования для проверки |
|---|---|
| macOS 15+ на Apple Silicon | Apple Command Line Tools |
| Linux x86-64 | Ubuntu 24.04 или совместимая система, CPU x86-64-v3, Clang 16+ и системный линкер |
| Windows 10/11 x64 | Clang 16+, MSVC Build Tools с комплектом C++ и Windows SDK |

Если Clang отсутствует в PATH, укажите абсолютный путь к clang или clang.exe в переменной `BLOOD_CC`. Для старых процессоров Linux можно задать `BLOODY_SKY_QEMU=/usr/bin/qemu-x86_64-static` с путём к отдельно установленному QEMU. Команды для macOS и Linux

```sh
./bloody-sky --version
./bloody-sky plan examples/offline
./bloody-sky run examples/offline
```

Команды для Windows PowerShell

```powershell
.\bloody-sky.exe --version
.\bloody-sky.exe plan examples\offline
.\bloody-sky.exe run examples\offline
```

В отчёте найдите `directory`. Готовая библиотека находится в его подпапке `candidate`. Храните `.runs` локально, в ней могут быть исходники. Бюджет модели по умолчанию нулевой.

Для внешних заданий требуются отдельная установка Sky 6.0.0, маршрут OmniRoute и явное разрешение на передачу каждого файла. Телеметрией воркеров управляет Sky. Проверка настройки без отправки данных доступна через команду `telemetry status`. Локальные запуски не отправляют сводки.

[Инструкции, ограничения и исходники](https://github.com/teo-nex/BLOODY-SKY/tree/v0.1.1). Лицензии Blood и его зависимостей включены в `.tools`, лицензии Python и загрузчика PyInstaller в `notices`.
