from configs import settings
from utils.ai_request import upload_file, create_response
from utils.csv_reader import read_csv_file
from utils.db_utils import (
    get_service_id_by_code,
    update_service,
    insert_service,
)


def update_data(id, data):
    """Обновляет существующую услугу по её идентификатору."""
    update_service(id, data)


def insert_data(data):
    """Добавляет новую услугу в базу данных."""
    insert_service(data)


def check_service(row):
    """Возвращает id услуги по её коду или None, если услуга не найдена."""
    services = get_service_id_by_code(row['code'])
    if services:
        return services[0][0]
    else:
        return None


def read_data():
    """Читает данные услуг из файла с помощью AI и возвращает их в JSON-формате."""
    prompt = "Прочитай данные из файла верни ответ в формате json [{code, name}]"

    uploaded_id = upload_file(settings.DATA_CONFIG['service_file_path'])
    content = [
        {"type": "text", "text": prompt},
        {"type": "file", "file": {"file_id": uploaded_id}},
    ]
    return create_response(content)


def util_load_service():
    """Загружает услуги из CSV-файла: обновляет существующие и добавляет новые."""
    data = read_data()
    print(data)
    # keys = ('code', 'name', 'uet_v', 'uet_d')
    # csv_data = read_csv_file(keys)
    # with open('load_service.log', 'a', encoding='utf8') as log_file:
    #     for row in csv_data:
    #         service_id = check_service(row)
    #         if service_id:
    #             msg = f"Update service code: {row['code']} \n"
    #             update_data(service_id, row)
    #         else:
    #             msg = f"Insert service code: {row['code']} \n"
    #             insert_data(row)
    #         log_file.write(msg)
