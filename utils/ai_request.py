import os

import openai
from configs import settings
from utils.logging_utils import get_logger

logger = get_logger(__name__)


def _build_client():
    """Создаёт клиент OpenAI и проверяет, что API-ключ действительно задан."""
    api_key = os.getenv("OPENAI_API_KEY") or settings.AI_CONFIG.get("api_key")
    if not api_key:
        logger.error("Не задан API-ключ для доступа к AI-сервису")
        raise ValueError(
            "Не задан API-ключ. Укажите его в configs/settings.py "
            "(AI_CONFIG['api_key']) или в переменной окружения OPENAI_API_KEY."
        )

    logger.info("AI-клиент инициализирован: %s", settings.AI_CONFIG["base_url"])
    return openai.OpenAI(
        api_key=api_key,
        base_url=settings.AI_CONFIG["base_url"],
    )


client = _build_client()


def create_response(content):
    model = settings.AI_CONFIG["model"]
    logger.info("Отправка запроса к AI-модели %s (длина запроса: %d символов)", model, len(content))
    try:
        response = client.chat.completions.create(
            model=model,
            max_completion_tokens=settings.AI_CONFIG.get(
                "max_completion_tokens", 64000
            ),
            messages=[
                {
                    "role": "user",
                    "content": content,
                },
            ],
        )
    except Exception:
        logger.exception("Ошибка при выполнении запроса к AI-модели %s", model)
        raise

    logger.info("Ответ от AI-модели %s получен", model)
    return response.choices[0].message.content


def upload_file(file_path):
    logger.info("Загрузка файла в AI-сервис: %s", file_path)
    try:
        with open(file_path, "rb") as file:
            response = client.files.create(
                file=file,
                purpose="assistants",
            )
    except Exception:
        logger.exception("Ошибка при загрузке файла в AI-сервис: %s", file_path)
        raise

    logger.info("Файл загружен, id: %s", response.id)
    return response.id
