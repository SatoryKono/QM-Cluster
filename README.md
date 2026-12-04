# QM-Cluster

Парсер BRSCCP читает расчётный лог и записывает результаты рядом с входным файлом. В команде ниже замените `case.log` путём к вашему логу.

```sh
python brsccp_parser.py case.log --json --csv
```

Можно указать один из флагов или оба. Для примера из репозитория используйте `test_data.txt`.

[Архитектурные требования и нормативные источники](docs/00-project/NORMATIVE_SOURCES.md)

## Запуск Python

Из клона: `python brsccp_parser.py test_data.txt --json --csv`. Скрипт также
запускается по абсолютному пути из другого рабочего каталога. Корень сборки
Python — `src/python/`. Установка для разработки: `python -m pip install ./src/python`.
