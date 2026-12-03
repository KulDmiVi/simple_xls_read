import os

import openai
from configs import settings


def _build_client():
    """Создаёт клиент OpenAI и проверяет, что API-ключ действительно задан."""
    api_key = os.getenv("OPENAI_API_KEY") or settings.AI_CONFIG.get("api_key")
    if not api_key:
        raise ValueError(
            "Не задан API-ключ. Укажите его в configs/settings.py "
            "(AI_CONFIG['api_key']) или в переменной окружения OPENAI_API_KEY."
        )

    return openai.OpenAI(
        api_key=api_key,
        base_url=settings.AI_CONFIG["base_url"],
    )


client = _build_client()


def create_response(content):
    try:
        response = client.chat.completions.create(
            model=settings.AI_CONFIG["model"],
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
    except Exception as e:
        print(e)
        raise

    return response.choices[0].message.content


def upload_file(file_path):
    try:
        with open(file_path, "rb") as file:
            response = client.files.create(
                file=file,
                purpose="assistants",
            )
    except Exception as e:
        print(e)
        raise

    return response.id
