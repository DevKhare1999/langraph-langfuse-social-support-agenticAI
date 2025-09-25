import json
import requests
from bs4 import BeautifulSoup
from fastapi import APIRouter, Depends, HTTPException
from app.schemas.analyze import AnalyzeIn, AnalyzeOut
from app.routers.deps import get_current_user
from app.core.config import get_settings

# OpenAI: use the modern SDK
from openai import OpenAI

router = APIRouter(prefix="/analyze", tags=["analyze"])

@router.post("", response_model=AnalyzeOut)
def analyze(payload: AnalyzeIn, user=Depends(get_current_user)):
    s = get_settings()
    if not payload.url:
        raise HTTPException(status_code=400, detail="URL is required")

    full_url = f"https://r.jina.ai/{payload.url}"

    try:
        resp = requests.get(full_url, timeout=20)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.content, "html.parser")
        html_content = str(soup)

        client = OpenAI(api_key=s.OPENAI_API_KEY)

        completion = client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are a markdown text scraper. Extract to JSON with schema "
                        '{"name": ..., "price": ..., "description": ...}. '
                        "Return ONLY a JSON string parsable by json.loads, no extra text."
                    ),
                },
                {
                    "role": "user",
                    "content": f"Analyze the following HTML content:\n\n{html_content}",
                },
            ],
            temperature=0.2,
            max_tokens=1200,
        )
        response_text = completion.choices[0].message.content.strip()

        # Robustly extract JSON (handles raw JSON or fenced ```json blocks)
        def extract_json(text: str) -> dict:
            if "```json" in text:
                inner = text.split("```json", 1)[1]
                inner = inner.split("```", 1)[0]
                return json.loads(inner)
            if "```" in text:
                inner = text.split("```", 1)[1]
                inner = inner.split("```", 1)[0]
                return json.loads(inner)
            return json.loads(text)

        obj = extract_json(response_text)

        return AnalyzeOut(
            name=obj.get("name"),
            price=obj.get("price"),
            description=obj.get("description"),
        )

    except requests.exceptions.RequestException as e:
        raise HTTPException(status_code=502, detail=f"Error fetching the URL: {e}")
    except (json.JSONDecodeError, KeyError) as e:
        raise HTTPException(status_code=500, detail=f"Model returned invalid JSON: {e}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"An error occurred: {e}")
