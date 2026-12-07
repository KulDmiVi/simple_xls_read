import json
from pathlib import Path

from configs import settings
from utils.ai_request import create_response
from utils.db_utils import (
    insert_tariff,
    get_service_id_by_code,
    get_contract_id_by_number,
    get_unit_id_by_code,
    get_tariff,
    update_tariff
)
from utils.file_reader import extract_text
from utils.logging_utils import get_logger

logger = get_logger(__name__)

PROCESS_CONFIG = {
    'contract_number': '.Платные_2026',
    'contract_grouping': 'Услуги',
    'contract_resolution': '2026',
    'unit_code': '28',
    'tariff_type': 2,  # action_as_count
    'beg_date': '2026-12-01',  # дата начала нового тарифа
    'end_date': '2026-11-30'   # дата закрытия тарифа
}

def read_data():
    """Читает услуги из файла и возвращает список словарей code/name/price.
    """
    path = Path(settings.DATA_CONFIG['service_file_path'])
    logger.info("Чтение услуг из файла: %s", path)
    prompt = (
        "Верни ВСЕ строки таблицы в виде JSON-массива объектов вида "
        '[{"code":"...","name":"...", "price": "..."}]. Только JSON, без markdown и комментариев.'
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


def get_contract_unit_ids(
        contract_number: str,
        contract_grouping: str,
        contract_resolution: str,
        unit_code: str
) -> tuple:
    """
    Получает ID договора и единицы измерения из БД.

    Args:
        contract_number: номер договора.
        contract_grouping: группа,
        contract_resolution: основание,
        unit_code: код единицы измерения.

    Returns:
        Tuple из (contract_id, unit_id).

    Raises:
        ValueError: если ID не найдены.
    """
    logger.info("Поиск ID договора по номеру: %s", contract_number)
    contract_ids = get_contract_id_by_number(contract_number, contract_grouping, contract_resolution)

    if not contract_ids:
        logger.error("Договор с номером %s не найден в БД.", contract_number)
        raise ValueError(f"Договор с номером {contract_number} не найден.")

    logger.info("Найден ID договора: %s", contract_ids[0][0])

    logger.info("Поиск ID единицы измерения по коду: %s", unit_code)
    unit_ids = get_unit_id_by_code(unit_code)

    if not unit_ids:
        logger.error("Единица измерения с кодом %s не найдена в БД.", unit_code)
        raise ValueError(f"Единица измерения с кодом {unit_code} не найдена.")

    logger.info("Найден ID единицы измерения: %s", unit_ids[0][0])
    return contract_ids[0][0], unit_ids[0][0]


def normalize_row(item) -> dict:
    """
    Извлекает данные услуги из записи.

    Args:
        item: словарь с данными услуги (code, name, price).

    Returns:
        Словарь с полями: code, name, price.
    """
    item['code'] = str("".join(str(item['code']).split()))
    try:
        item['price'] = float(str("".join(str(item['price']).split('='))))

    except ValueError:
        logger.warning("Не удалось извлечь цену из строки: %s", item['price'])
        item['price'] = None
    logger.debug("Извлечены данные услуги: %s", item)
    return item


def validate_service_ids(service_ids: list, service_code: str) -> bool:
    """
    Проверяет корректность найденных ID услуги.

    Args:
        service_ids: список найденных ID.
        service_code: код услуги для логирования.

    Returns:
        True, если ID корректны (ровно один найден).
    """
    if len(service_ids) > 1:
        logger.warning("Найдено более одной услуги с кодом %s: %d записей. Пропускаем.", service_code, len(service_ids))
        return False
    if len(service_ids) == 0:
        logger.warning("Не найдено ни одной услуги с кодом %s. Пропускаем.", service_code)
        return False

    logger.debug("Для кода %s найден ровно один ID: %s", service_code, service_ids[0][0])
    return True


def insert_tariff_record(
        contract_id: int,
        unit_id: int,
        service_id: int,
        price: float,
        tariff_type: int,
        beg_date: str
):
    """
    Вставляет тариф в БД.
    Args:
        contract_id: ID договора.
        unit_id: ID единицы измерения.
        service_id: ID услуги.
        price: цена.
        tariff_type: тип тарифа.
        beg_date: дата начала действия.
    """
    tariff_data = {
        'contract_id': contract_id,
        'tariff_type': tariff_type,
        'service_id': service_id,
        'unit_id': unit_id,
        'price': price,
        'beg_date': beg_date
    }

    try:
        insert_tariff(tariff_data)
        logger.info(
            "Тариф успешно добавлен: договор = %s, услуга = %s, цена = %s, дата_начала = %s",
            contract_id, service_id, price, beg_date
        )
    except Exception:
        logger.exception("Ошибка при вставке тарифа для услуги %s. Данные: %s", service_id, tariff_data)
        raise


def get_current_tariff_by_service(service_id, contract_id):
    data = {
        'date': PROCESS_CONFIG['beg_date'],
        'service_id': service_id,
        'contract_id': contract_id
    }
    tarriff_ids = get_tariff(data)
    return tarriff_ids


def util_tariff_insert():
    """Основной процесс: считывает Excel, извлекает данные и вставляет тарифы в БД."""

    logger.info("Запуск процесса импорта тарифов ")
    try:
        tariffs = read_data()
        contract_id, unit_id = get_contract_unit_ids(
            PROCESS_CONFIG['contract_number'],
            PROCESS_CONFIG['contract_grouping'],
            PROCESS_CONFIG['contract_resolution'],
            PROCESS_CONFIG['unit_code']
        )
        processed_count = 0
        skipped_count = 0

        for item in tariffs:
            service = normalize_row(item)

            if service['price'] is None:
                skipped_count += 1
                logger.debug("Строка %s: пропущена из-за отсутствия цены", service['code'])
                continue

            service_ids = get_service_id_by_code(service['code'])
            if not validate_service_ids(service_ids, service['code']):
                skipped_count += 1
                continue

            service_id = service_ids[0][0]
            tariff_ids = get_current_tariff_by_service(service_id, contract_id)

            try:
                insert_tariff_record(
                    contract_id=contract_id,
                    unit_id=unit_id,
                    service_id=service_id,
                    price=service['price'],
                    tariff_type=PROCESS_CONFIG['tariff_type'],
                    beg_date=PROCESS_CONFIG['beg_date']
                )
            except Exception:
                skipped_count += 1
                logger.exception(
                    "Строка %s: ошибка при вставке тарифа для услуги %s",
                    item, service['code']
                )
                continue

            if tariff_ids:
                logger.info("Закрываем текущий тариф %s", tariff_ids[0][0])
                update_tariff(tariff_ids[0][0], PROCESS_CONFIG['end_date'])

            processed_count += 1

        logger.info(
            "Обработка завершена. Обработано: %d, пропущено: %d, всего строк: %d",
            processed_count, skipped_count, len(tariffs)
        )

    except Exception:
        logger.exception("Критическая ошибка при выполнении импорта")
        raise
    finally:
        logger.info("Завершение процесса импорта тарифов.")
