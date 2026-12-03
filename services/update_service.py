import json
from pathlib import Path

from configs import settings
from services.update_tariff import clear_df
from utils.ai_request import create_response
from utils.file_reader import extract_odt_services, extract_text
from utils.csv_reader import read_csv_file
from utils.db_utils import (
    get_service_id_by_code,
    update_service,
    insert_service,
)






def check_service(row):
    """Возвращает id услуги по её коду или None, если услуга не найдена."""
    services = get_service_id_by_code(row['code'])
    if services:
        return services[0][0]
    else:
        return None


def read_data():
    """Читает услуги из файла и возвращает список словарей code/name/price.

    Для ODT таблица парсится детерминированно, без участия AI. Остальные
    форматы извлекаются в текст и разбираются моделью.
    """
    path = Path(settings.DATA_CONFIG['service_file_path'])
    prompt = (
        "Верни ВСЕ строки таблицы в виде JSON-массива объектов вида "
        '[{"code":"...","name":"..."}]. Только JSON, без markdown и комментариев.'
    )
    file_text = extract_text(path)
    response = create_response(f"{prompt}\n\nДанные файла:\n{file_text}")

    data = json.loads(response)
    if isinstance(data, dict):
        data = next(
            (value for value in data.values() if isinstance(value, list)),
            [],
        )
    return data


def clean_code(param):
    """Удалить пробелы из кода услуги"""
    if param is None:
        return param
    return "".join(str(param).split())


def update_service_process(services):
    for service in services:
        service['code']=clean_code(service['code'])
        service_id = check_service(service)
        if not service_id:
            insert_service(service)



def util_load_service():
    """Загружает услуги из CSV-файла: обновляет существующие и добавляет новые."""
    data = read_data()
    update_service_process(data)

