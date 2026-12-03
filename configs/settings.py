"""Файл настроек приложения."""

DB_CONFIG = {
    "host": "127.0.0.1",
    "port": 3307,
    "database": "s11",
    "user": "dbuser",
    "password": "dbpassword",
}

AI_CONFIG = {
    "base_url": "https://api.ranvik.ru/v1",
    "api_key": "",
    "model":"gpt-5.6-terra",
    "max_completion_tokens": 64000,
}

LOG_CONFIG = {
    "level": "INFO",
    "path": "./logs/app.log",
}

DATA_CONFIG = {
    "service_file_path": "./data/price_diamed.odt",

}