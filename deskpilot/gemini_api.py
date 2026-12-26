"""Minimal Gemini Developer API transport: no paid-provider fallback."""
import json
import re
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from .config import env

class GeminiError(RuntimeError):
    def __init__(self, status_code, code):
        self.status_code = status_code
        self.code = code
        super().__init__(f"Gemini request failed ({status_code}: {code})")


def request(model, method, body):
    key = env('GEMINI_API_KEY', '')
    if not key:
        raise GeminiError(0, 'MISSING_API_KEY')
    if not re.fullmatch(r'[A-Za-z0-9._-]+', model) or method not in {'generateContent', 'batchEmbedContents'}:
        raise ValueError('Invalid Gemini endpoint')
    req = Request(f'https://generativelanguage.googleapis.com/v1beta/models/{model}:{method}',
                  data=json.dumps(body).encode('utf-8'),
                  headers={'Content-Type':'application/json','x-goog-api-key':key}, method='POST')
    try:
        with urlopen(req, timeout=60) as response:
            return json.load(response)
    except HTTPError as exc:
        # Keep provider status, never provider message, raw input or credentials.
        code = 'HTTP_ERROR'
        try:
            status = json.loads(exc.read()).get('error', {}).get('status', '')
            if re.fullmatch(r'[A-Z_]{1,50}', status):
                code = status
        except Exception:
            pass
        raise GeminiError(exc.code, code) from None
    except (URLError, TimeoutError):
        raise GeminiError(0, 'NETWORK_ERROR') from None


def generate(model, parts, instruction, schema=None):
    config = {'temperature':0.0, 'maxOutputTokens':2048}
    if schema is not None:
        config.update(responseMimeType='application/json', responseJsonSchema=schema)
    data = request(model, 'generateContent', {
        'systemInstruction':{'parts':[{'text':instruction}]},
        'contents':[{'role':'user','parts':parts}],
        'generationConfig':config,
    })
    candidates = data.get('candidates', [])
    if not candidates or candidates[0].get('finishReason') != 'STOP':
        raise GeminiError(0, 'NO_COMPLETE_RESPONSE')
    text = ''.join(p.get('text','') for p in candidates[0].get('content',{}).get('parts',[]) if not p.get('thought'))
    if not text.strip():
        raise GeminiError(0, 'EMPTY_RESPONSE')
    return text.strip()
