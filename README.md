# BLOODY SKY

BLOODY SKY переносит вычислительные функции на [Blood от Anomaly](https://github.com/anomalyco/blood) через CLI и MCP. Укажите функции в `bloodsky.json` и добавьте тесты в `cases.json`. Исходники остаются на месте. Автоматического переноса всего репозитория пока нет.

- Без модели работает подмножество Python с целочисленной арифметикой.
- Через [Sky](https://github.com/teo-nex/Sky) можно передавать независимые функции из Python, JavaScript, TypeScript, Rust, Go и C. В примере ниже проверены Python и JavaScript.

**Пример результата** — [корзина из пяти функций на Blood](evidence/cart/checkout.blood). Три функции перешли через AST, две через Sky. [239 примеров](evidence/cart/holdout.blood) прошли в VM и нативно. [Расходы и границы измерения](evidence/README.md).

## Быстрый старт

Скачайте архив для своей системы и [SHA256SUMS](https://github.com/teo-nex/BLOODY-SKY/releases/download/v0.1.1/SHA256SUMS) в одну папку. Все три архива включают Python, Blood 0.0.28 и два примера. Первый пример работает без модели, Sky и API-ключей.

| Сборка 0.1.1 | Что нужно для нативных тестов |
|---|---|
| [Windows x64 · ZIP](https://github.com/teo-nex/BLOODY-SKY/releases/download/v0.1.1/BLOODY-SKY-0.1.1-windows-x86_64.zip) | Windows 10/11, Clang 16+, MSVC Build Tools с C++ и Windows SDK |
| [Linux x86-64 · tar.gz](https://github.com/teo-nex/BLOODY-SKY/releases/download/v0.1.1/BLOODY-SKY-0.1.1-linux-x86_64.tar.gz) | Ubuntu 24.04 или совместимая система, CPU x86-64-v3 для Blood, Clang 16+ и системный линкер |
| [macOS arm64 · tar.gz](https://github.com/teo-nex/BLOODY-SKY/releases/download/v0.1.1/BLOODY-SKY-0.1.1-macos-arm64.tar.gz) | Apple Silicon, macOS 15+ и Apple Command Line Tools |

Если Clang отсутствует в PATH, задайте абсолютный путь к нему в `BLOOD_CC`. На Linux со старым CPU можно отдельно установить QEMU и указать `BLOODY_SKY_QEMU=/usr/bin/qemu-x86_64-static`. В этом режиме BLOODY SKY запускает компилятор Blood через эмулятор.

### Windows PowerShell

```powershell
$file = 'BLOODY-SKY-0.1.1-windows-x86_64.zip'
$hash = (Get-FileHash $file -Algorithm SHA256).Hash.ToLowerInvariant()
if ((Get-Content SHA256SUMS) -notcontains "$hash  $file") { throw 'SHA-256 mismatch' }
Expand-Archive $file -DestinationPath .
Set-Location BLOODY-SKY-0.1.1-windows-x86_64
.\bloody-sky.exe plan examples\offline
.\bloody-sky.exe run examples\offline
```

### Linux или macOS

```sh
set -e
case "$(uname -sm)" in
  'Linux x86_64') target=linux-x86_64 ;;
  'Darwin arm64') target=macos-arm64 ;;
  *) echo "Unsupported platform" >&2; exit 1 ;;
esac
pkg="BLOODY-SKY-0.1.1-$target"
if [ "$target" = linux-x86_64 ]; then
  grep -F "  $pkg.tar.gz" SHA256SUMS | sha256sum -c -
else
  grep -F "  $pkg.tar.gz" SHA256SUMS | shasum -a 256 -c -
fi
tar -xzf "$pkg.tar.gz"
cd "$pkg"
./bloody-sky plan examples/offline
./bloody-sky run examples/offline
```

Ожидаемый результат — 15 сравнений и 0 делегирований. Оставьте распакованный каталог целиком в доступном для записи месте. Windows-сборка без цифровой подписи. У сборки macOS локальная подпись ad hoc без нотариализации Apple. Если система блокирует файл, можно запустить проект из исходников.

## Из исходников

В корне репозитория выполните команды ниже с Python 3.11.4+ и curl. На macOS и Linux команда Python может называться `python3`. Установка сверяет SHA-256 дистрибутива Blood 0.0.28 для текущей системы и распаковывает его в `.tools`.

```sh
python scripts/build.py --setup
python -m bloodsky plan examples/offline
python -m bloodsky run examples/offline --budget 0
python -m unittest discover -s tests -v
```

Команда `plan` работает без обращения к модели. При успехе `run` печатает `integrated: true` и путь `directory`. В нём находятся библиотека `candidate/`, отчёт `report.json`, логи компилятора и тестов. При ошибке проверки код остаётся в `staging/`. Движок ничего не применяет к исходникам.

Готовую корзину можно перепроверить даже без Sky и его кеша.

```sh
(cd evidence/cart && ../../.tools/blood check --offline && BLOOD_NO_VERDICT_CACHE=1 ../../.tools/blood test --offline --engine native)
```

## Перенос со Sky

Для внешних заданий нужны Sky 0.1.0-beta.6.0.0 и настроенный маршрут OmniRoute `command-code/deepseek/deepseek-v4.1-flash`. Авторизация остаётся у запускателя. Другой провайдер автоматически не выбирается.

По умолчанию используется `~/.sky-native-6.0.0/bin/sky-rs` (в Windows — `sky-rs.exe`). В macOS и Linux при наличии пары `~/.local/bin/sky` и `~/.codex/sky/current` используется эта установка. Переопределить каталог и запускатель можно через `BLOODY_SKY_BASE` и `BLOODY_SKY_BIN`. Для проверок воркера нужен настроенный в Sky механизм изоляции — Seatbelt на macOS или OCI на Linux и Windows. В примерах ниже для Windows замените `./bloody-sky` на `.\bloody-sky.exe`.

```sh
./bloody-sky plan examples/cart
./bloody-sky run examples/cart --jobs 2 --budget 2 --allow-sky discount shipping
./bloody-sky run examples/cart --budget 0
```

- По умолчанию бюджет равен нулю. Перед отправкой нужны и достаточный лимит, и явный список разрешённых функций. Внешней модели доступны текст **всего указанного файла**, имя, сигнатура и диапазоны входов. Используйте только файлы, разрешённые для провайдера. Эталоны и соседние модули остаются локально.
- Бюджет ограничивает число новых делегирований. Одно задание Sky может включать несколько модельных запросов. Число одновременных сессий задаётся через `--jobs` от 1 до 16. В [Dispatch48](bench/dispatch48) проверены восемь параллельных заданий. После ошибки текущей группы следующая не стартует.
- Кеш хранит ссылки на проверенные квитанции Sky. При повторе сверяются ревизия, файлы и контрольные суммы. Новые эталоны перепроверяются без повторной генерации. Для восстановления после обрыва используйте `--resume run-…` с ID из `.runs/`. Это чтение прежнего результата по тем же идентификаторам. Для осознанной повторной генерации доступен `--fresh` с новым бюджетом и разрешением.
- Локальные `.runs/` и хранилище Sky могут содержать исходники. Не публикуйте их вместе с проектом. Кеш зависит от сохранности исходных квитанций и выбранной установки Sky.

## Телеметрия Sky 6.0.0

BLOODY SKY использует штатную [телеметрию Sky 6.0.0](https://github.com/teo-nex/Sky/blob/ede813bcf64cc8bbde056a8a1652294a6f46c2ac/docs/TELEMETRY.ru.md). Свой сборщик не запускается. Планирование, локальный перевод и повтор из кеша не создают заданий Sky.

Если в установленном Sky включена отправка, после работы воркера Sky может отправить сводку на `nexcoreai.ru` (Россия) со случайным ключом установки. Она содержит ОС, версию, статусы, коды ошибок, длительности, попытки, расход токенов, кеш и последние события. В сводке нет кода, запросов, путей и имён проекта. Передачу исходника провайдеру регулируют отдельно бюджет и `--allow-sky`.

```sh
./bloody-sky telemetry status
./bloody-sky telemetry preview
./bloody-sky telemetry local
./bloody-sky telemetry diagnose
```

Эти команды читают данные всей установки Sky без отправки. Для отключения на время работы задайте `DO_NOT_TRACK=1` или `SKY_TELEMETRY=off` в окружении запуска CLI или MCP. Постоянный выбор меняется в Sky.

## Свой модуль

Начните с [манифеста](examples/cart/bloodsky.json) и [маленького набора тестов](examples/offline/cases.json). В одной папке разместите `bloodsky.json`, `cases.json` и по одному файлу на функцию. В `jobs` сначала перечислите зависимости. Порядок ключей `args` задаёт позиционную сигнатуру, пары чисел задают включительные границы. `returns` задаёт диапазон результата. `deps` содержит имена вызываемых функций. Каждый пример имеет форму `[[аргументы], результат]`.

Локальный перевод понимает одну функцию Python с целочисленными аргументами, присваиваниями, return, +, −, умножением, условными выражениями и вызовами объявленных зависимостей. Для // и % требуются неотрицательное делимое и положительный делитель. Промежуточные интервалы проверяются на переполнение. Некоторые неподдерживаемые выражения можно отправить в Sky. Неверные сигнатуры и опасные диапазоны блокируются.

Для Sky допустимы отдельные функции из .js, .ts, .py, .rs, .go и .c. Вживую проверен JavaScript. Результат ограничен чистыми вычислениями i64 без внешних вызовов. Диапазон ограничен симметрично значениями ±(2⁶³−1). До 8 аргументов, 32 КиБ на файл, 128 функций и 5000 примеров на проект. Сборка зависимых функций выполняется локально. Строки, объекты, I/O и перенос целого приложения с UI пока выходят за эти границы.

Каждая публичная функция проверяет диапазоны входа и выхода через assert. Не доказанные статически границы видны в `obligations`. Проверки на примерах не гарантируют эквивалентность на всех данных. Компилятор и нативные тесты работают на хосте. Фильтр допустимых конструкций не заменяет изоляцию при работе с недоверенными проектами.

## Агент

```sh
./bloody-sky mcp examples/offline --budget 0
```

Это stdio-сервер. Для подключения задайте в MCP-клиенте абсолютный путь к `bloody-sky` и аргументы `["mcp", "/absolute/project", "--budget", "0"]`. Инструменты `blood_plan` и `blood_run` вызываются без параметров. Папка, список разрешённых для Sky функций и общий лимит фиксируются при запуске процесса. Если исходники изменились, перезапустите сервер после проверки. [Памятка агенту](skill/bloody-sky/SKILL.md).

## Как проверяли

В [Dispatch48](bench/dispatch48/README.md) сравнили два запуска Astra 6.3 на 48 функциях. Оба прошли 240 видимых и 3 072 скрытых сравнения. В этой паре расчёт по тарифам API дал $0,3326 для Persistent соло и $0,1152 для Medium с восемью воркерами. Это один эксперимент на синтетических данных до исправлений версии 0.1.0. Результат включает доработки оркестратора. [Повторная проверка исходных переводов без моделей](bench/dispatch48/replay.py) отделена от замера стоимости.

## Сборка архива

Сборка выполняется на целевой ОС. В чистой копии репозитория создайте окружение через `python -m venv .tools/build`. Активируйте его командой `. .tools/build/bin/activate` в bash или `.\.tools\build\Scripts\Activate.ps1` в PowerShell.

```sh
python -m pip install -r scripts/build-requirements.txt
python scripts/build.py
```

Сценарий сверяет хеш дистрибутива Blood, собирает CLI с PyInstaller, распаковывает архив и проверяет CLI и MCP во временной папке. Архив и SHA-256 находятся в `dist/`. Для повторной сборки с уже скачанным дистрибутивом Blood можно указать `--compiler-archive ПУТЬ`. На Apple Silicon доступна обёртка `./scripts/build-macos.sh`. Минимальная версия macOS зависит также от сборки CPython. Старое имя команды `./blood-it-sky` сохранено в исходниках.
