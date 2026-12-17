import os
import time
from google import genai
from google.genai import types


def ask_ai(
    prompt: str,
    system_instruction: str = (
        "Ты учебный ИИ-помощник платформы StudyMate. "
        "Отвечай понятно, по шагам и с конкретными примерами для студентов и менторов. "
        "Пиши аккуратно: избегай сырого LaTeX вроде $...$ или \times, используй понятный текст, "
        "списки и обычные математические знаки (×, +, -, =, /)."
    ),
    model: str = "gemini-3.5-flash-lite",
    retries: int = 2,
) -> str:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        return "Ключ GEMINI_API_KEY не задан в переменных окружения."

    clean_prompt = (prompt or "").strip()
    if not clean_prompt:
        return "Пустой запрос — напишите вопрос для ИИ-помощника."

    client = genai.Client(api_key=api_key)

    for attempt in range(retries + 1):
        try:
            response = client.models.generate_content(
                model=model,
                contents=clean_prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                ),
            )
            text = getattr(response, "text", None)
            return (text or "").strip() or "Модель вернула пустой ответ."
        except Exception as exc:
            err_str = str(exc)
            if ("503" in err_str or "UNAVAILABLE" in err_str) and attempt < retries:
                time.sleep(1.5 * (attempt + 1))
                continue
            return f"Ошибка при обращении к Gemini API: {exc}"
