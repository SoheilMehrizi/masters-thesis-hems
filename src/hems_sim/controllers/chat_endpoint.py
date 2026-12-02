"""OpenAI-compatible Chat Completions and Responses transport."""

import json
from http.client import HTTPException
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .model_protocol import ModelReply, ProviderError, unique_fields


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, new_url):
        return None


class ChatEndpoint:
    def __init__(self, base_url, model, *, api_key=None, timeout_seconds=45, protocol='chat'):
        target = urlsplit(base_url)
        loopback = target.hostname in ('localhost', '127.0.0.1', '::1')
        if (not target.hostname or target.username or target.password or target.query or target.fragment
                or not (target.scheme == 'https' or (target.scheme == 'http' and loopback))):
            raise ValueError('Use an HTTPS base URL or an HTTP loopback URL without URL credentials')
        if not model or timeout_seconds <= 0:
            raise ValueError('A model ID and positive timeout are required')
        if protocol not in ('chat', 'responses'):
            raise ValueError('Expected chat or responses protocol')
        endpoint = base_url.rstrip('/')
        suffix = '/responses' if protocol == 'responses' else '/chat/completions'
        self.endpoint = endpoint if endpoint.endswith(suffix) else endpoint + suffix
        self.model = model
        self._protocol = protocol
        self._api_key = api_key
        self._timeout = timeout_seconds
        self._opener = build_opener(_NoRedirect())

    def __call__(self, system_prompt, user_message):
        if self._protocol == 'responses':
            body = dict(model=self.model, instructions=system_prompt, input=user_message, store=False)
        else:
            body = dict(model=self.model, messages=[
                dict(role='system', content=system_prompt), dict(role='user', content=user_message),
            ])
        payload = json.dumps(body).encode('utf-8')
        headers = {'Content-Type': 'application/json', 'Accept': 'application/json'}
        if self._api_key:
            headers['Authorization'] = f'Bearer {self._api_key}'
        request = Request(self.endpoint, data=payload, headers=headers)
        try:
            with self._opener.open(request, timeout=self._timeout) as response:
                expected_length = getattr(response, 'length', None)
                raw = response.read(1_000_001)
        except (URLError, OSError, ValueError, HTTPException) as error:
            status = getattr(error, 'code', None)
            # Distinguish the failure kind for pilot diagnostics; never includes headers or the key.
            inner = getattr(error, 'reason', error)
            if isinstance(status, int):
                # Keep the service's own short explanation (response body only; the
                # request, its headers and the key are never included).
                detail = ''
                try:
                    detail = error.read(400).decode('utf-8', 'replace').strip().replace('\n', ' ')
                except Exception:
                    pass
                if self._api_key:
                    detail = detail.replace(self._api_key, '[REDACTED]')
                reason = f'Model endpoint returned HTTP {status}' + (f': {detail[:300]}' if detail else '')
            elif isinstance(inner, TimeoutError) or 'timed out' in str(inner).lower():
                reason = 'Model endpoint timed out'
            elif 'name resolution' in str(inner).lower() or 'getaddrinfo' in str(inner).lower():
                reason = 'Model endpoint unreachable (DNS resolution failed)'
            else:
                reason = f'Model endpoint unreachable ({type(inner).__name__})'
            raise ProviderError(reason) from None

        try:
            if len(raw) > 1_000_000:
                raise ValueError('Response exceeds size limit')
            if expected_length is not None and len(raw) != expected_length:
                raise ValueError('Truncated response')
            data = json.loads(raw, object_pairs_hook=unique_fields)
            if self._protocol == 'responses':
                if data['status'] != 'completed':
                    raise ValueError('Incomplete response')
                parts = [part['text'] for item in data['output'] if item['type'] == 'message'
                         and item.get('role') == 'assistant'
                         for part in item['content'] if part['type'] == 'output_text']
                if not parts:
                    raise ValueError('Missing output text')
                content = ''.join(parts)
                token_fields = ('input_tokens', 'output_tokens')
            else:
                choice = data['choices'][0]
                content = choice['message']['content']
                if choice.get('finish_reason') not in (None, 'stop'):
                    raise ValueError('Incomplete chat response')
                token_fields = ('prompt_tokens', 'completion_tokens')
            model = data.get('model', self.model)
            if not isinstance(content, str) or not isinstance(model, str):
                raise ValueError('Invalid model response')
            usage = data.get('usage') or {}
            if not isinstance(usage, dict):
                raise ValueError('Invalid usage metadata')
        except (ValueError, TypeError, KeyError, IndexError, RecursionError):
            raise ProviderError('Invalid or incomplete model endpoint response') from None

        def token_count(name):
            value = usage.get(name)
            return value if type(value) is int and value >= 0 else None

        return ModelReply(content, model, *(token_count(field) for field in token_fields))
