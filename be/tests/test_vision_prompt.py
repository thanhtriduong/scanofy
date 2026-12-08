import hashlib

import pytest
from pydantic import ValidationError

from app.commands.vision_worker import CHANDRA_PROMPT, VINTERN_LITERAL_PROMPT, resolve_prompt
from app.core.config import Settings


def test_legacy_prompt_stays_byte_identical():
    prompt, version = resolve_prompt("vintern")
    assert version == "ocr-v1"
    assert hashlib.sha256(prompt.encode()).hexdigest() == "9bf8da8cc0db6e06158f4a271403d53693c350460c7bf253b181bf2bb7351853"
    assert Settings(_env_file=None).vintern_prompt_profile == "ocr_v1"


def test_literal_prompt_is_explicit_opt_in_and_does_not_change_chandra():
    assert resolve_prompt("vintern", "literal_v2") == (VINTERN_LITERAL_PROMPT, "ocr-literal-v2")
    assert resolve_prompt("chandra", "literal_v2") == (CHANDRA_PROMPT, "ocr-v1")
    with pytest.raises(ValidationError):
        Settings(_env_file=None, vintern_prompt_profile="typo")
    with pytest.raises(ValueError):
        resolve_prompt("vintern", "typo")
