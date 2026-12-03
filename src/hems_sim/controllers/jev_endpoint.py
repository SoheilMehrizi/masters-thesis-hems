"""Jev (typesafe/jev-1.14) adapter for the workflow's decision points.

Jev is not a chat model: /v1/systemone takes a `state` and typed `questions`
(noul = yes/no probability, choice = one of named options with criteria, score =
ordinal scale) and returns per-question answers with a confidence and option
probabilities (format recorded in reports/setup/jev_probe.json, 2026-12-02).

This adapter presents each workflow consultation (D1 routing, D2 diagnostic tool,
D5 intervention) as ONE `choice` question over exactly the offered choices, with
each option's criteria built from the public snapshot only (for D5: the
candidate's command, Twin prediction and noise-free Twin scores). It returns the
workflow's standard reply {"request_id", "choice"}, so validation, fallback and
the independent gate are unchanged. Jev's confidence and probabilities are kept
in `records` for gate calibration (P7.9); they never bypass validation.
"""
import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener

from .model_protocol import ModelReply, ProviderError

JEV_PATH = '/systemone'


class JevEndpoint:
    def __init__(self, base_url, model, *, api_key, timeout_seconds=45):
        if not model or timeout_seconds <= 0:
            raise ValueError('A model ID and positive timeout are required')
        self.endpoint = base_url.rstrip('/') + JEV_PATH
        self.model, self._api_key, self._timeout = model, api_key, timeout_seconds
        self._opener = build_opener()
        self.records = []

    @staticmethod
    def criteria(body):
        """Option descriptions from the public snapshot (no evaluator data)."""
        choices = body['choices']
        context = json.loads(body['snapshot']['context_json']) if body.get('snapshot') else {}
        outcomes = {c['candidate_id']: c for c in context.get('candidate_outcomes', [])}
        scores = context.get('candidate_scores', {})
        described = body.get('choice_descriptions') or {}
        out = {}
        for choice in choices:
            if choice in described:
                out[choice] = described[choice]
            elif choice in outcomes:
                c = outcomes[choice]
                action = ', '.join(f'{k} {v:.3f}' for k, v in c['action'].items())
                p = c.get('prediction', {})
                text = f"Command: {action}. Predicted indoor {p.get('temperature_c', float('nan')):.2f} C"
                if choice in scores:
                    text += '. Twin scores: ' + ', '.join(f'{k} {v}' for k, v in scores[choice].items())
                out[choice] = text
            else:
                out[choice] = choice.replace('_', ' ')
        return out

    def __call__(self, system_prompt, user_message):
        body = json.loads(user_message)
        context = json.loads(body['snapshot']['context_json']) if body.get('snapshot') else {}
        state = {key: context[key] for key in ('objective', 'contract', 'diagnosis') if key in context}
        state['decision_point'] = body['point']
        # The chat reply-format sentences do not apply to typed questions.
        state['role_instruction'] = system_prompt.split(' Return JSON')[0]
        if 'diagnosis' in body:
            state['diagnostic_tool_output'] = body['diagnosis']
        request = dict(model=self.model, state={'text': json.dumps(state, sort_keys=True)}, questions={
            'decision': {'type': 'choice',
                         'instructions': ['Choose the option that is best under the stated objective and contract.'],
                         'criteria': self.criteria(body)}})
        headers = {'Content-Type': 'application/json', 'Accept': 'application/json',
                   'Authorization': f'Bearer {self._api_key}'}
        http = Request(self.endpoint, data=json.dumps(request).encode('utf-8'), headers=headers)
        try:
            with self._opener.open(http, timeout=self._timeout) as response:
                raw = response.read(1_000_001)
        except HTTPError as error:
            detail = error.read(300).decode('utf-8', 'replace').replace(self._api_key, '[REDACTED]')
            raise ProviderError(f'Model endpoint returned HTTP {error.code}: {detail}') from None
        except (URLError, OSError) as error:
            inner = getattr(error, 'reason', error)
            kind = 'timed out' if isinstance(inner, TimeoutError) or 'timed out' in str(inner).lower() else \
                f'unreachable ({type(inner).__name__})'
            raise ProviderError(f'Model endpoint {kind}') from None
        try:
            reply = json.loads(raw)
            answer = reply['answers']['decision']
            choice = answer['choice']
            usage = reply.get('usage') or {}
        except (ValueError, KeyError, TypeError):
            raise ProviderError('Jev reply did not contain a decision answer') from None
        self.records.append(dict(request_id=body.get('request_id'), point=body['point'], choices=body['choices'],
                                 choice=choice, confidence=answer.get('confidence'),
                                 probabilities=answer.get('probabilities'), model=reply.get('model')))
        content = json.dumps({'request_id': body['request_id'], 'choice': choice})
        return ModelReply(content, reply.get('model') or self.model, usage.get('input_tokens'),
                          usage.get('output_tokens'))
