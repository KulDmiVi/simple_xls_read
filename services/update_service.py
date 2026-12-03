import json
from pathlib import Path

from configs import settings
from utils.ai_request import create_response
from utils.file_reader import extract_text
from utils.db_utils import (
    get_service_id_by_code,
    insert_service,
)
from utils.logging_utils import get_logger
from utils.preview_utils import ServicePreview

logger = get_logger(__name__)


def check_service(service):
    """Возвращает id услуги по её коду или None, если услуга не найдена."""
    services = get_service_id_by_code(service['code'])
    if services:
        return services[0][0]
    else:
        return None


def read_data():
    """Читает услуги из файла и возвращает список словарей code/name.
    """
    path = Path(settings.DATA_CONFIG['service_file_path'])
    logger.info("Чтение услуг из файла: %s", path)
    prompt = (
        "Верни ВСЕ строки таблицы в виде JSON-массива объектов вида "
        '[{"code":"...","name":"..."}]. Только JSON, без markdown и комментариев.'
    )
    file_text = extract_text(path)
    response = create_response(f"{prompt}\n\nДанные файла:\n{file_text}")

    try:
        data = json.loads(response)
    except json.JSONDecodeError:
        logger.exception("AI вернул ответ, который не удалось разобрать как JSON")
        raise

    if isinstance(data, dict):
        data = next(
            (value for value in data.values() if isinstance(value, list)),
            [],
        )
    logger.info("Получено услуг из файла: %d", len(data))
    return data


def clean_code(param):
    """Удалить пробелы из кода услуги"""
    if param is None:
        return param
    return "".join(str(param).split())


def insert_service_process(services):
    inserted = 0
    for service in services:
        service_id = check_service(service)
        if not service_id:
            insert_service(service)
            inserted += 1
            logger.debug("Добавлена услуга с кодом: %s", service['code'])
    logger.info("Обработано услуг: %d, добавлено новых: %d", len(services), inserted)



def util_load_service(tk_root):
    """Загружает услуги из CSV-файла: обновляет существующие и добавляет новые."""
    logger.info("Запуск загрузки услуг")
    data = read_data()
    for service in data:
        service['code'] = clean_code(service.get('code'))
    preview = ServicePreview(data, tk_root)
    if not preview.confirmed:
        logger.info("Загрузка услуг отменена пользователем")
        return
    insert_service_process(data)
    logger.info("Загрузка услуг завершена")

