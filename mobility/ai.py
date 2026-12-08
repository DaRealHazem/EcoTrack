import json
import os
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class AIServiceError(Exception):
    pass


def generate_recommendation(trip_summary):
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise AIServiceError(
            "Le conseil IA est désactivé : configurez la variable OPENAI_API_KEY."
        )

    payload = {
        "model": os.environ.get("OPENAI_MODEL", "gpt-4o-mini"),
        "messages": [
            {
                "role": "system",
                "content": (
                    "Tu es le conseiller mobilité durable d'EcoTrack. Réponds en français, "
                    "en 2 ou 3 phrases, avec une action concrète, réaliste et encourageante. "
                    "Ne prétends pas connaître les itinéraires ou horaires en temps réel."
                ),
            },
            {
                "role": "user",
                "content": (
                    "Propose un conseil adapté à ces statistiques de déplacements, "
                    "sans demander ni révéler de données personnelles : "
                    f"{json.dumps(trip_summary, ensure_ascii=False)}"
                ),
            },
        ],
        "temperature": 0.4,
        "max_tokens": 180,
    }
    request = Request(
        "https://api.openai.com/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    started = time.perf_counter()
    try:
        with urlopen(request, timeout=8) as response:
            response_data = json.loads(response.read().decode("utf-8"))
    except HTTPError as error:
        raise AIServiceError("Le service IA a refusé la demande. Réessayez plus tard.") from error
    except (URLError, TimeoutError) as error:
        raise AIServiceError(
            "Le service IA ne répond pas pour le moment. Réessayez dans quelques instants."
        ) from error
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise AIServiceError("La réponse du service IA est illisible. Réessayez plus tard.") from error

    try:
        recommendation = response_data["choices"][0]["message"]["content"].strip()
    except (KeyError, IndexError, TypeError, AttributeError) as error:
        raise AIServiceError("Le service IA a renvoyé une réponse inattendue.") from error
    if not recommendation:
        raise AIServiceError("Le service IA n’a pas proposé de conseil. Réessayez.")
    return {
        "recommendation": recommendation[:1200],
        "latency_ms": round((time.perf_counter() - started) * 1000),
    }
