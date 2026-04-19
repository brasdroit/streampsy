import boto3
from botocore.config import Config
import os
import logging
from .config import get_settings

logger = logging.getLogger("streampsy.storage")
settings = get_settings()


def get_r2_client():
    return boto3.client(
        "s3",
        endpoint_url=f"https://{settings.r2_account_id}.r2.cloudflarestorage.com",
        aws_access_key_id=settings.r2_access_key_id,
        aws_secret_access_key=settings.r2_secret_access_key,
        config=Config(signature_version="s3v4"),
        region_name="auto",
    )


def upload_video(local_path: str, object_key: str) -> str:
    """Upload une vidéo sur R2, retourne l'URL publique."""
    client = get_r2_client()
    with open(local_path, "rb") as f:
        client.put_object(
            Bucket=settings.r2_bucket_name,
            Key=object_key,
            Body=f,
            ContentType="video/mp4",
        )
    logger.info(f"Vidéo uploadée : {object_key}")
    return f"{settings.r2_public_url}/{object_key}"


def delete_video(object_key: str):
    client = get_r2_client()
    client.delete_object(Bucket=settings.r2_bucket_name, Key=object_key)
    logger.info(f"Vidéo supprimée : {object_key}")
