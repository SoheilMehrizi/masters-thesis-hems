"""Jev adapter (/v1/systemone): one typed choice question over exactly the offered
options, public-snapshot criteria, standard workflow reply, confidence retained."""
import json
import unittest

from hems_sim.controllers.jev_endpoint import JevEndpoint
from hems_sim.controllers.model_protocol import ProviderError


class _Response:
    def __init__(self, body):
        self.body = body

    def read(self, limit):
        return self.body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class _Opener:
    def __init__(self, answer):
        self.answer, self.sent = answer, None

    def open(self, request, timeout):
        self.sent = json.loads(request.data)
        return _Response(json.dumps(self.answer).encode())


CONTEXT = json.dumps({
    'objective': 'lexicographic', 'contract': {'comfort_low_c': 22.5}, 'diagnosis': {'status': 'hypothesis'},
    'twin_ranking': ['b', 'a'],
    'candidate_outcomes': [{'candidate_id': 'b', 'action': {'hvac': .1, 'battery': 0., 'ev': 1.},
                            'prediction': {'temperature_c': 22.6}},
                           {'candidate_id': 'a', 'action': {'hvac': .2, 'battery': 0., 'ev': 1.},
                            'prediction': {'temperature_c': 23.}}],
    'candidate_scores': {'b': {'energy_cost': 1.1}, 'a': {'energy_cost': 1.2}}})
MESSAGE = json.dumps({'snapshot': {'context_json': CONTEXT}, 'point': 'D5', 'choices': ['b', 'a'],
                      'request_id': 'rid'})


class JevEndpointTest(unittest.TestCase):
    def endpoint(self, answer):
        endpoint = JevEndpoint('https://example.invalid/v1', 'typesafe/jev-1.14', api_key='KEY')
        endpoint._opener = _Opener(answer)
        return endpoint

    def test_request_and_reply(self):
        endpoint = self.endpoint({'model': 'jev-1.14.0', 'usage': {'input_tokens': 10, 'output_tokens': 5},
                                  'answers': {'decision': {'type': 'choice', 'choice': 'b', 'confidence': .9,
                                                           'probabilities': {'b': .9, 'a': .1}}}})
        reply = endpoint('Role: intervention. Decision: D5. Return JSON with exactly request_id and choice.', MESSAGE)
        self.assertEqual(json.loads(reply.content), {'request_id': 'rid', 'choice': 'b'})
        self.assertEqual((reply.input_tokens, reply.output_tokens), (10, 5))
        sent = endpoint._opener.sent
        self.assertEqual(endpoint.endpoint, 'https://example.invalid/v1/systemone')
        self.assertEqual(list(sent['questions']['decision']['criteria']), ['b', 'a'])
        self.assertIn('Predicted indoor 22.60 C', sent['questions']['decision']['criteria']['b'])
        state = json.loads(sent['state']['text'])
        self.assertNotIn('Return JSON', state['role_instruction'])
        self.assertNotIn('twin_ranking', state)  # the ranking is not handed over as an answer key
        self.assertEqual(endpoint.records[0]['confidence'], .9)
        self.assertNotIn('KEY', json.dumps(sent))

    def test_malformed_reply_is_provider_error(self):
        with self.assertRaises(ProviderError):
            self.endpoint({'answers': {}})('Role', MESSAGE)
