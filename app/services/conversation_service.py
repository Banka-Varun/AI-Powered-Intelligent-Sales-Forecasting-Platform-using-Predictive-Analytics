"""Safe transcript extraction; optional Groq, with accurate fallback labels."""
import json
import re
import httpx
from app.config import get_settings


def _fallback(transcript: str) -> dict:
    lines = [x.strip(' -•\t') for x in re.split(r'[\n.!?]+', transcript) if x.strip(' -•\t')]
    lines = [line[:400] for line in lines[:100]]
    concerns = [line for line in lines if re.search(r'\b(concern|issue|problem|worr|expensive|budget|difficult|risk)\w*\b', line, re.I)][:5]
    tasks = [line for line in lines if re.search(r'\b(will|need to|follow up|send|schedule|call back|share|prepare)\b', line, re.I)][:7]
    return {'summary': '. '.join(lines[:3])[:1000], 'key_points': lines[:5],
            'customer_concerns': concerns,
            'action_items': [{'task': item, 'assignee': None, 'due_date': None} for item in tasks],
            'next_steps': tasks[:3], 'engine': 'rule_based'}


def summarize(transcript: str, meeting_type: str) -> dict:
    settings = get_settings()
    # A Groq API key is OPTIONAL. If not configured, use strictly local extraction.
    key = getattr(settings, 'groq_api_key', '')
    model = getattr(settings, 'groq_model', 'openai/gpt-oss-20b')
    if key:
        try:
            prompt = ('Extract ONLY transcript-supported facts. Return a JSON object with keys '
                      'summary (string), key_points (list of strings), customer_concerns '
                      '(list of strings), action_items (list of objects with task, assignee, '
                      'due_date), next_steps (list of strings). Missing assignee/due_date MUST '
                      'be null. No markdown. Meeting type: ' + meeting_type)
            with httpx.Client(timeout=20.0, trust_env=False, follow_redirects=False) as client:
                resp = client.post('https://api.groq.com/openai/v1/chat/completions',
                    headers={'Authorization': 'Bearer ' + key}, json={
                        'model': model, 'temperature': 0,
                        'messages': [{'role': 'system', 'content': prompt},
                                     {'role': 'user', 'content': transcript}]})
            resp.raise_for_status()
            raw = resp.json()['choices'][0]['message']['content'].strip()
            if raw.startswith('```'):
                raw = re.sub(r'^```(?:json)?\s*|\s*```$', '', raw).strip()
            data = json.loads(raw)
            required = ('summary', 'key_points', 'customer_concerns', 'action_items', 'next_steps')
            if not isinstance(data, dict) or any(k not in data for k in required):
                raise ValueError('Invalid AI structure')
            if not isinstance(data['summary'], str) or not all(isinstance(data[k], list) for k in required[1:]):
                raise ValueError('Invalid AI field type')
            from app.schemas.module5 import SummaryResult
            validated = SummaryResult(meeting_type=meeting_type, engine='groq', **data)
            return validated.model_dump(exclude={'interaction_id', 'lead_id', 'meeting_type', 'saved'})
        except (httpx.HTTPError, ValueError, KeyError, TypeError, IndexError):
            pass
    return _fallback(transcript)
