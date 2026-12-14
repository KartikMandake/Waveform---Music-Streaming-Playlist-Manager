import boto3
from functools import lru_cache
from botocore.config import Config

from waveform.core.config import Settings


def _s3_config(endpoint: str | None, **extra) -> Config:
    return Config(signature_version="s3v4", s3={"addressing_style": "path" if endpoint else "virtual"}, **extra)


def create_storage_client(settings: Settings):
    """S3-compatible storage: local MinIO or private AWS S3 / S3-compatible bucket."""
    endpoint = settings.s3_endpoint_url or None
    return boto3.client(
        "s3",
        endpoint_url=endpoint,
        region_name=settings.s3_region,
        aws_access_key_id=settings.s3_access_key.get_secret_value() or None,
        aws_secret_access_key=settings.s3_secret_key.get_secret_value() or None,
        config=_s3_config(
            endpoint,
            connect_timeout=2,
            read_timeout=2,
            retries={"max_attempts": 0},
            request_checksum_calculation="when_required",
            response_checksum_validation="when_required",
        ),
    )


@lru_cache(maxsize=4)
def _signer(endpoint, region, access, secret):
    return boto3.client(
        "s3",
        endpoint_url=endpoint,
        region_name=region,
        aws_access_key_id=access,
        aws_secret_access_key=secret,
        config=_s3_config(endpoint),
    )


def presigned_object(settings, key, seconds):
    endpoint = settings.s3_endpoint_url or None
    client = _signer(
        endpoint,
        settings.s3_region,
        settings.s3_access_key.get_secret_value() or None,
        settings.s3_secret_key.get_secret_value() or None,
    )
    return client.generate_presigned_url(
        "get_object",
        Params={"Bucket": settings.s3_bucket, "Key": key},
        ExpiresIn=max(1, min(settings.media_token_seconds, int(seconds))),
    )
