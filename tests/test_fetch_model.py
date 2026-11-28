import hashlib
import io
from unittest.mock import patch

import pytest

from scripts import fetch_model


def test_corrupt_config_is_detected_and_refetched(tmp_path):
    config = tmp_path / "config.json"
    config.write_bytes(b"broken")
    expected = b'{"model_type":"bert"}'
    checksum = hashlib.sha256(expected).hexdigest()
    with patch.object(fetch_model, "FILES", {"config.json": checksum}):
        with patch.object(fetch_model, "urlopen", return_value=io.BytesIO(b"incomplete")):
            with pytest.raises(ValueError, match="config.json"):
                fetch_model.download(tmp_path)
        assert config.read_bytes() == b"broken"
        with patch.object(fetch_model, "urlopen", return_value=io.BytesIO(expected)):
            fetch_model.download(tmp_path)
        assert config.read_bytes() == expected
        with patch.object(fetch_model, "urlopen", side_effect=AssertionError("unexpected network call")):
            fetch_model.download(tmp_path)
