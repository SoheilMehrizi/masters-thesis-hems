"""P8.7 direct home scheduling: reply validation and fallback accounting."""
import json
import unittest

from hems_sim.controllers.direct_home import DirectReplyError, decide, parse_reply
from hems_sim.controllers.model_protocol import ModelReply, ProviderError

ALLOWED = frozenset({'hvac', 'battery', 'ev'})


def replying(**fields):
    def provider(_system, message):
        request_id = json.loads(message)['request_id']
        return ModelReply(json.dumps(dict(dict(request_id=request_id), **fields)), 'test-model', 10, 5)
    return provider


class DirectHomeTests(unittest.TestCase):
    def test_valid_reply_and_fenced_json(self):
        self.assertEqual(parse_reply('{"request_id": "a", "hvac": 0.5, "battery": -1, "ev": 1}', 'a', ALLOWED),
                         (.5, -1., 1.))
        fenced = '```json\n{"request_id": "a", "hvac": 0, "battery": 0, "ev": 0}\n```'
        self.assertEqual(parse_reply(fenced, 'a', ALLOWED), (0., 0., 0.))

    def test_rejections(self):
        bad = ['not json', '{"request_id": "b", "hvac": 0, "battery": 0, "ev": 0}',
               '{"request_id": "a", "hvac": 2, "battery": 0, "ev": 0}',
               '{"request_id": "a", "hvac": 0, "battery": 0, "ev": -0.1}',
               '{"request_id": "a", "hvac": "0", "battery": 0, "ev": 0}',
               '{"request_id": "a", "hvac": 0, "battery": 0}']
        for content in bad:
            with self.assertRaises(DirectReplyError):
                parse_reply(content, 'a', ALLOWED)
        with self.assertRaises(DirectReplyError):
            parse_reply('{"request_id": "a", "hvac": 0, "battery": 0.5, "ev": 0}', 'a', frozenset({'hvac', 'ev'}))
        self.assertIsNone(parse_reply('{"request_id": "a", "hvac": null, "battery": null, "ev": null}', 'a', ALLOWED))

    def test_decide_records_every_outcome(self):
        commands, event = decide({'x': 1}, replying(hvac=.25, battery=0, ev=1), ALLOWED)
        self.assertEqual((commands, event['status'], event['model']), ((.25, 0., 1.), 'accepted', 'test-model'))
        commands, event = decide({'x': 1}, replying(hvac=None, battery=None, ev=None), ALLOWED)
        self.assertEqual((commands, event['status']), (None, 'abstained'))
        commands, event = decide({'x': 1}, replying(hvac=5, battery=0, ev=0), ALLOWED)
        self.assertEqual((commands, event['status'], event['detail']), (None, 'invalid_output', 'command_out_of_bounds'))

        def failing(*_):
            raise ProviderError('quota')
        commands, event = decide({'x': 1}, failing, ALLOWED)
        self.assertEqual((commands, event['status']), (None, 'provider_failure'))


if __name__ == '__main__':
    unittest.main()
