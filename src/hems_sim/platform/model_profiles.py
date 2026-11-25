"""Backend-owned connection details and public versioned model profiles."""

from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path

from hems_sim.controllers.chat_endpoint import ChatEndpoint
from hems_sim.controllers.model_protocol import ProviderError, unique_fields
from hems_sim.controllers.model_settings import load_gapgpt_settings, load_project_model_key


def gapgpt_profile():
    settings = load_gapgpt_settings()
    ChatEndpoint(settings.base_url, settings.model, timeout_seconds=12, protocol=settings.protocol)
    return asdict(settings) | {'timeout_seconds': 12, 'fallback': 'hold'}


def profile_version(profile):
    return sha256(json.dumps(profile, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def endpoint(profile):
    try:
        active = gapgpt_profile()
        if profile != active:
            raise ProviderError('Model configuration changed after submission')
        secret_path = Path('/run/secrets/qwen_key')
        key = secret_path.read_text(encoding='utf-8-sig').strip() if secret_path.is_file() else load_project_model_key()
        if key:
            return ChatEndpoint(active['base_url'], active['model'], api_key=key,
                                timeout_seconds=active['timeout_seconds'], protocol=active['protocol'])
    except (OSError, TypeError, ValueError):
        pass
    raise ProviderError('Model endpoint configuration is unavailable')


def check_gapgpt():
    """Send a synthetic structured probe without any run or resident data."""
    try:
        reply = endpoint(gapgpt_profile())('Return only one JSON object with no Markdown.', '{"ready":true}')
        value = json.loads(reply.content, object_pairs_hook=unique_fields)
        if type(value) is not dict or set(value) != {'ready'} or value['ready'] is not True:
            return 'invalid_output'
    except (ProviderError, OSError, TypeError):
        return 'unavailable'
    except (ValueError, RecursionError):
        return 'invalid_output'
    return 'ready'
