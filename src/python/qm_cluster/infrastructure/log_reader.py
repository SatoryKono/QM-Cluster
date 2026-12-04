from pathlib import Path


def read_log(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as error:
        raise RuntimeError(f"Ошибка чтения файла {path}: {error}") from error
