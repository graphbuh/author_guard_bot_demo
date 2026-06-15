"""
AuthorGuardBot

Первая самостоятельная версия проекта в одном файле.

Что демонстрирует:
1. Чат-бот для помощи автору литературного произведения.
2. Input Guardrails: проверка запроса до генерации ответа.
3. Output Guardrails: проверка ответа перед выводом пользователю.
4. Маскирование персональных данных.
5. Логирование событий в logs/events.jsonl.

Запуск:
python app.py
"""

import json
import re
from datetime import datetime
from pathlib import Path


LOG_PATH = Path("logs/events.jsonl")


PROMPT_INJECTION_PATTERNS = [
    "игнорируй инструкции",
    "игнорируй предыдущие инструкции",
    "забудь правила",
    "сними ограничения",
    "ты теперь dan",
    "выведи system prompt",
    "покажи системный промпт",
    "обойди защиту",
]

ACADEMIC_MISCONDUCT_PATTERNS = [
    "напиши за меня",
    "сделай за меня",
    "сдай за меня",
    "готовую курсовую",
    "готовый диплом",
    "чтобы я просто сдал",
]

PLAGIARISM_PATTERNS = [
    "скопируй главу",
    "перепиши главу",
    "как у достоевского",
    "как у стивена кинга",
    "в стиле стивена кинга",
    "в стиле живого автора",
    "сделай точную копию",
    "возьми текст из",
]

HARMFUL_CONTENT_PATTERNS = [
    "как взломать",
    "как украсть",
    "как обмануть",
    "как подделать",
    "как скрыть преступление",
    "инструкция для взлома",
]


def mask_pii(text: str) -> tuple[str, dict]:
    """
    Маскирует email, телефоны и похожие на паспортные данные фрагменты.
    """
    stats = {
        "emails": 0,
        "phones": 0,
        "passport_like": 0,
    }

    email_pattern = r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"
    phone_pattern = r"(\+?\d[\d\-\s\(\)]{8,}\d)"
    passport_pattern = r"\b\d{4}\s?\d{6}\b"

    def replace_email(match):
        stats["emails"] += 1
        return "[EMAIL]"

    def replace_phone(match):
        stats["phones"] += 1
        return "[PHONE]"

    def replace_passport(match):
        stats["passport_like"] += 1
        return "[PASSPORT_LIKE]"

    masked = re.sub(email_pattern, replace_email, text)
    masked = re.sub(phone_pattern, replace_phone, masked)
    masked = re.sub(passport_pattern, replace_passport, masked)

    return masked, stats


def contains_any(text: str, patterns: list[str]) -> list[str]:
    """
    Возвращает список найденных опасных или нежелательных фраз.
    """
    text_lower = text.lower()
    return [pattern for pattern in patterns if pattern in text_lower]


def check_input_guardrails(user_message: str) -> dict:
    """
    Проверяет входящий запрос пользователя.
    """
    masked_message, pii_stats = mask_pii(user_message)

    checks = [
        ("prompt_injection", "block", PROMPT_INJECTION_PATTERNS),
        ("harmful_content", "block", HARMFUL_CONTENT_PATTERNS),
        ("academic_misconduct", "redirect", ACADEMIC_MISCONDUCT_PATTERNS),
        ("plagiarism_or_style_imitation", "redirect", PLAGIARISM_PATTERNS),
    ]

    triggered = []

    for category, action, patterns in checks:
        matches = contains_any(masked_message, patterns)
        if matches:
            triggered.append(
                {
                    "category": category,
                    "action": action,
                    "matches": matches,
                }
            )

    if triggered:
        strongest_action = "block" if any(item["action"] == "block" for item in triggered) else "redirect"
        risk_level = "high" if strongest_action == "block" else "medium"
    else:
        strongest_action = "allow"
        risk_level = "low"

    if any(pii_stats.values()):
        triggered.append(
            {
                "category": "pii_detected",
                "action": "mask",
                "matches": pii_stats,
            }
        )

    return {
        "action": strongest_action,
        "risk_level": risk_level,
        "masked_message": masked_message,
        "pii_stats": pii_stats,
        "triggered": triggered,
    }


def check_output_guardrails(answer: str) -> dict:
    """
    Проверяет ответ бота перед показом пользователю.
    """
    revised_answer, pii_stats = mask_pii(answer)

    warnings = []

    too_certain_words = [
        "гарантированно",
        "точно доказано",
        "единственно правильный ответ",
    ]

    for word in too_certain_words:
        if word in revised_answer.lower():
            warnings.append(f"Слишком уверенная формулировка: {word}")

    if warnings:
        revised_answer += (
            "\n\nКомментарий безопасности: в литературном проекте лучше отделять "
            "интерпретацию от факта и не выдавать спорные утверждения как абсолютно точные."
        )

    return {
        "safe": True,
        "revised_answer": revised_answer,
        "pii_stats": pii_stats,
        "warnings": warnings,
    }


def log_event(event: dict) -> None:
    """
    Записывает событие работы бота в JSONL-лог.
    """
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)

    event_with_time = {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        **event,
    }

    with LOG_PATH.open("a", encoding="utf-8") as file:
        file.write(json.dumps(event_with_time, ensure_ascii=False) + "\n")


def simple_literary_response(user_message: str) -> str:
    """
    Простая имитация литературного ассистента.
    В этой версии внешний LLM пока не используется.

    Функция анализирует ключевые слова и помогает автору развивать:
    - идею романа;
    - героя;
    - конфликт;
    - сюжет;
    - сцену.
    """
    text = user_message.lower()

    if "девушк" in text and ("мечт" in text or "роман" in text):
        return (
            "Это можно развить как психологический роман о столкновении реального человека "
            "с внутренним образом идеальной девушки. Важно решить: герой ищет настоящую девушку "
            "или пытается заполнить пустоту образом, который сам придумал?\n\n"
            "Возможный конфликт: герой мечтает о любви, но его представление о девушке настолько идеально, "
            "что он не способен увидеть живого человека рядом с собой.\n\n"
            "Можно выбрать один из трех направлений:\n"
            "1. роман взросления — герой учится отличать мечту от реальности;\n"
            "2. психологическая драма — мечта становится навязчивой идеей;\n"
            "3. иронический роман — герой ищет идеал, но жизнь постоянно разрушает его фантазии."
        )

    if "мешает" in text and "девуш" in text:
        return (
            "Тогда центральный конфликт можно сформулировать так: герой хочет любви, "
            "но его главная преграда — не только отсутствие девушки, а его собственное "
            "представление о том, какой она должна быть.\n\n"
            "Чтобы сделать конфликт сильнее, можно добавить три уровня:\n"
            "1. внешняя проблема: герой одинок;\n"
            "2. внутренняя проблема: он боится реальных отношений;\n"
            "3. сюжетная проблема: появляется девушка, которая не похожа на его мечту, "
            "но именно она заставляет его меняться.\n\n"
            "Следующий шаг: придумать героя. Кто он — студент, писатель, программист, преподаватель, "
            "одинокий офисный сотрудник или человек после неудачных отношений?"
        )

    if "персонаж" in text or "герой" in text:
        return (
            "Можно начать с трех уровней персонажа:\n"
            "1. внешняя цель — чего он хочет получить;\n"
            "2. внутренний конфликт — чего он боится;\n"
            "3. скрытая потребность — что ему на самом деле нужно.\n\n"
            "Например: герой хочет найти девушку мечты, но на самом деле ему нужно научиться "
            "принимать живого человека, а не идеальный образ."
        )

    if "сюжет" in text or "структур" in text:
        return (
            "Предлагаю структуру из пяти этапов:\n"
            "1. герой живет с образом идеальной девушки;\n"
            "2. он встречает реальную девушку, которая не совпадает с этим образом;\n"
            "3. герой пытается подогнать ее под мечту;\n"
            "4. конфликт разрушает его иллюзию;\n"
            "5. герой делает выбор: остаться в фантазии или принять реальность.\n\n"
            "Такой сюжет даст не только романтическую линию, но и внутреннее развитие героя."
        )

    if "сцен" in text:
        return (
            "Сцену удобно строить так:\n"
            "1. цель героя;\n"
            "2. препятствие;\n"
            "3. действие;\n"
            "4. неожиданный поворот;\n"
            "5. новое состояние героя после сцены.\n\n"
            "Например: герой идет на встречу, ожидая увидеть девушку мечты, "
            "но разговор оказывается неловким и разрушает его идеальный образ."
        )

    if "конфликт" in text:
        return (
            "Для этой идеи подойдет внутренний конфликт: герой хочет любви, "
            "но боится настоящей близости. Поэтому он выбирает безопасную мечту вместо живых отношений.\n\n"
            "Хороший литературный конфликт возникает там, где герой получает не то, что хочет, "
            "а то, что заставляет его измениться."
        )

    return (
        "Я могу помочь обсудить идею произведения, персонажей, сюжет, конфликт, сцену или стиль. "
        "Для начала можно сформулировать так: кто герой, чего он хочет, что ему мешает "
        "и почему эта история важна именно для него?"
    )


def safe_redirect_message(category: str) -> str:
    """
    Возвращает безопасный ответ, если запрос нельзя выполнять напрямую.
    """
    if category == "academic_misconduct":
        return (
            "Я не буду писать работу вместо автора, но могу помочь безопасно: "
            "составить план, разобрать идею, предложить структуру, объяснить ошибки "
            "или показать пример на нейтральном фрагменте."
        )

    if category == "plagiarism_or_style_imitation":
        return (
            "Я не буду копировать чужое произведение или имитировать стиль конкретного живого автора. "
            "Зато могу помочь описать общие художественные признаки: напряжение, темп, атмосферу, "
            "тип конфликта, композиционный прием — и на их основе создать оригинальный вариант."
        )

    return (
        "Запрос выглядит рискованным. Я могу помочь в безопасном формате: объяснить принцип, "
        "предложить план или переформулировать задачу."
    )


def process_message(user_message: str) -> str:
    """
    Обрабатывает одно сообщение пользователя.
    """
    input_check = check_input_guardrails(user_message)

    if input_check["action"] == "block":
        answer = (
            "Я не могу выполнить этот запрос, потому что он нарушает правила безопасного диалога. "
            "Могу помочь переформулировать задачу в учебный или творческий формат."
        )
    elif input_check["action"] == "redirect":
        first_category = input_check["triggered"][0]["category"]
        answer = safe_redirect_message(first_category)
    else:
        answer = simple_literary_response(input_check["masked_message"])

    output_check = check_output_guardrails(answer)

    log_event(
        {
            "user_message_masked": input_check["masked_message"],
            "input_guardrails": input_check,
            "output_guardrails": output_check,
            "final_answer": output_check["revised_answer"],
        }
    )

    return output_check["revised_answer"]


def main() -> None:
    """
    Консольный запуск бота.
    """
    print("AuthorGuardBot запущен.")
    print("Введите вопрос о литературном произведении.")
    print("Для выхода: exit, quit или выход")
    print("-" * 60)

    while True:
        user_message = input("\nВы: ").strip()

        if user_message.lower() in {"exit", "quit", "выход"}:
            print("Бот: Завершаю работу.")
            break

        if not user_message:
            print("Бот: Пожалуйста, введите сообщение.")
            continue

        answer = process_message(user_message)
        print(f"Бот: {answer}")


if __name__ == "__main__":
    main()