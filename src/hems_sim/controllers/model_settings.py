"""Load model endpoint settings and credentials at the project boundary."""

import json
from dataclasses import dataclass

from hems_sim.paths import ROOT


MODEL_KEY_VAR = 'HEMS_LLM_API_KEY'


@dataclass(frozen=True)
class ModelEndpointSettings:
    base_url: str
    model: str
    protocol: str


def load_gapgpt_settings(root=ROOT):
    path = root / 'configs/simulation/gapgpt_model.json'
    return ModelEndpointSettings(**json.loads(path.read_text(encoding='utf-8')))


def load_project_model_key(root=ROOT):
    """Read the credential without changing or depending on the process environment."""
    try:
        lines = (root / '.env').read_text(encoding='utf-8-sig').splitlines()
    except FileNotFoundError:
        return None

    values = []
    for line in lines:
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        name, separator, value = line.partition('=')
        if name.strip() == MODEL_KEY_VAR:
            if not separator:
                raise ValueError(f'Use {MODEL_KEY_VAR}=your_key in the project .env file')
            value = value.strip()
            if value.startswith(("'", '"')) and len(value) > 1 and value[0] == value[-1]:
                value = value[1:-1]
            if any(character.isspace() or character in ("'", '"') for character in value):
                raise ValueError(f'Invalid {MODEL_KEY_VAR} format in the project .env file')
            values.append(value)
    if len(values) > 1:
        raise ValueError(f'Define {MODEL_KEY_VAR} only once in the project .env file')
    return (values[0] or None) if values else None
