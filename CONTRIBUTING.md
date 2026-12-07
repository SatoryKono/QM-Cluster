# Разработка QM-Cluster

Работайте в ветке от main и указывайте номер задачи и проверенного коммита.
Назначение каталогов, границы модулей, интерфейсы и контракт обмена перечислены в
[нормативном указателе](docs/00-project/NORMATIVE_SOURCES.md).

## Проверки из чистого клона

Для Python 3.10+ установить средства сборки и проверок:
`python -m pip install build jsonschema`. Затем выполнить
`python -m build --wheel --outdir dist/python src/python` и передать путь
построенного архива в `python tests/acceptance/test_installed_python.py <wheel>`.
Исторический профиль: извлечь отдельное дерево коммита c70f0c7 и выполнить
`python tests/compat/probe.py <историческое-дерево> baseline.json`.
Текущий профиль: `python tests/compat/compatibility.py . compatibility.json`.

Для R 4.5.3 открыть сессию из корня и выполнить `renv::restore(prompt = FALSE)`.
Собственный qmclusterR собирается из клона отдельно, поэтому исключён из списка внешних зависимостей renv. Вложенный DESCRIPTION перечисляет рабочие и тестовые зависимости.
При их изменении обновить корневой lock-файл командой
`renv::snapshot(prompt = FALSE)`.
Собрать архив командой `R CMD build src/R/qm_cluster`. Проверить архив
командой `R CMD check --no-manual <архив>` и установить `R CMD INSTALL <архив>`.
Проверка установленного пакета из постороннего каталога:
`Rscript --vanilla <клон>/tests/acceptance/check_installed_r.R <клон>/tests/fixtures/brsccp/v1`.
Для отдельной библиотеки указать R_LIBS_USER при установке и проверке.

Архитектурные тесты требуют C-компилятор и Python:
`python tests/architecture/selftest.py controls.json --build <кэш>` и
`python tools/architecture.py . architecture.json --build <кэш> --mode target`.

## Слияние в main

Для `main` действует [правило слияния](https://github.com/SatoryKono/QM-Cluster/rules/28935699),
описанное в [main-ruleset.json](config/github/main-ruleset.json).
Оно требует запроса на слияние, разрешения обсуждений и успешного `qm-checks` от
GitHub Actions на актуальной ветке. Для проекта с одним сопровождающим число обязательных
одобрений — 0. Когда требуется научная или техническая экспертиза, автор запрашивает её
до слияния. В конфигурации отсутствуют исключения для обхода проверок.

Настройка применяется владельцем в GitHub → Settings → Rules → Rulesets через
импорт JSON. Наличие файла в Git не активирует защиту. Фактическое состояние
и испытание блокировки отслеживаются в [W38](https://github.com/SatoryKono/QM-Cluster/issues/44).
Для приёмки на тестовом запросе проверить блокировку при неуспешном или
отсутствующем `qm-checks`, затем восстановить тест и проверить доступность
обычного слияния именно для нового коммита.
