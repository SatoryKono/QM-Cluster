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
