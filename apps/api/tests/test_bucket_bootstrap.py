import importlib.util
import json
from pathlib import Path
from unittest.mock import Mock

import pytest
from botocore.exceptions import ClientError


source = Path(__file__).resolve().parents[3] / "infra/minio/bootstrap.py"
spec = importlib.util.spec_from_file_location("bucket_bootstrap", source)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def failure(code):
    return ClientError({"Error": {"Code": code}}, "test")


def test_bootstrap_creates_missing_private_bucket_without_unsupported_cors_api(monkeypatch):
    storage = Mock()
    storage.head_bucket.side_effect = failure("404")
    storage.get_bucket_policy.side_effect = failure("NoSuchBucketPolicy")
    monkeypatch.setattr(module, "create_storage_client", lambda settings: storage)
    module.bootstrap()
    storage.create_bucket.assert_called_once_with(Bucket="waveform-media")
    storage.put_bucket_cors.assert_not_called()
    storage.put_bucket_policy.assert_not_called()
    storage.close.assert_called_once()


def test_bootstrap_is_idempotent_and_preserves_existing_private_policy(monkeypatch):
    storage = Mock()
    storage.get_bucket_policy.return_value = {"Policy": json.dumps({"Statement": [{"Effect": "Deny", "Principal": "*"}]})}
    monkeypatch.setattr(module, "create_storage_client", lambda settings: storage)
    module.bootstrap()
    storage.create_bucket.assert_not_called()
    storage.delete_bucket_policy.assert_not_called()


@pytest.mark.parametrize("principal", ["*", {"AWS": "*"}, {"AWS": ["*"]}])
def test_bootstrap_rejects_anonymous_allow_policy(monkeypatch, principal):
    storage = Mock()
    storage.get_bucket_policy.return_value = {"Policy": json.dumps({"Statement": [{"Effect": "Allow", "Principal": principal}]})}
    monkeypatch.setattr(module, "create_storage_client", lambda settings: storage)
    with pytest.raises(RuntimeError, match="anonymous"):
        module.bootstrap()
    storage.close.assert_called_once()
