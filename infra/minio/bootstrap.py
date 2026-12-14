"""Idempotent local bucket bootstrap. Never grants anonymous object access."""
import json

from botocore.exceptions import ClientError

from waveform.core.config import get_settings
from waveform.core.storage import create_storage_client


def bootstrap():
    settings = get_settings()
    storage = create_storage_client(settings)
    try:
        try:
            storage.head_bucket(Bucket=settings.s3_bucket)
        except ClientError as error:
            if error.response["Error"]["Code"] not in ("404", "NoSuchBucket", "NotFound"):
                raise
            arguments = {"Bucket": settings.s3_bucket}
            if settings.s3_region != "us-east-1":
                arguments["CreateBucketConfiguration"] = {"LocationConstraint": settings.s3_region}
            storage.create_bucket(**arguments)
        # Private by default; do not replace an existing policy on reruns.
        try:
            policy = json.loads(storage.get_bucket_policy(Bucket=settings.s3_bucket)["Policy"])
            def anonymous_principal(principal):
                if principal == "*":
                    return True
                if isinstance(principal, dict):
                    return any(value == "*" or isinstance(value, list) and "*" in value for value in principal.values())
                return False

            if any(statement.get("Effect") == "Allow" and anonymous_principal(statement.get("Principal")) for statement in policy.get("Statement", [])):
                raise RuntimeError("Refusing to use a bucket with anonymous access enabled")
        except ClientError as error:
            if error.response["Error"]["Code"] != "NoSuchBucketPolicy":
                raise
        # Community MinIO does not implement PutBucketCors. Compose restricts
        # origins through MINIO_API_CORS_ALLOW_ORIGIN; the gateway is same-origin.
        print(json.dumps({"service": "minio-init", "status": "ready", "bucket": settings.s3_bucket, "anonymous_access": False}))
    finally:
        storage.close()


if __name__ == "__main__":
    bootstrap()
