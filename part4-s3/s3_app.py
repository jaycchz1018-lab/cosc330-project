import os
import platform
import socket
import sys
from datetime import datetime, timezone
from pathlib import Path

import boto3
from boto3.s3.transfer import S3UploadFailedError
from botocore.exceptions import BotoCoreError, ClientError

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from shared.integration import EventRecorder, load_lua_config


def create_report(path):
    system = platform.uname()
    contents = "\n".join(
        (
            f"generated_at_utc={datetime.now(timezone.utc).isoformat()}",
            f"hostname={socket.gethostname()}",
            f"platform={platform.platform()}",
            f"system={system.system}",
            f"release={system.release}",
            f"machine={system.machine}",
            f"process_id={os.getpid()}",
            "",
        )
    )
    path.write_text(contents, encoding="utf-8")
    return len(contents.encode("utf-8"))


def run_workflow(config, recorder, s3_client, directory):
    bucket = str(config["bucket"]).strip()
    region = str(config["region"])
    object_key = str(config["object_key"])
    source = Path(directory) / str(config["source_file"])
    download = Path(directory) / str(config["download_file"])
    if not bucket:
        raise ValueError("Set S3_BUCKET to the name of an existing bucket")
    if source.resolve() == download.resolve():
        raise ValueError("source_file and download_file must be different paths")

    recorder.record("s3_report_creation_started", filename=source.name)
    try:
        size = create_report(source)
    except OSError as error:
        recorder.record(
            "s3_report_creation_failed", filename=source.name, error=str(error)
        )
        raise
    recorder.record(
        "s3_report_created", filename=source.name, size_bytes=size
    )
    print(f"Created {source} ({size} bytes)")

    recorder.record("s3_upload_started", bucket=bucket, object_key=object_key)
    try:
        s3_client.upload_file(str(source), bucket, object_key)
    except (BotoCoreError, ClientError, S3UploadFailedError) as error:
        recorder.record(
            "s3_upload_failed",
            bucket=bucket,
            object_key=object_key,
            error=str(error),
        )
        raise
    recorder.record(
        "s3_upload_succeeded", bucket=bucket, object_key=object_key, size_bytes=size
    )
    print(f"Uploaded s3://{bucket}/{object_key}")

    recorder.record("s3_list_started", bucket=bucket)
    try:
        paginator = s3_client.get_paginator("list_objects_v2")
        keys = [
            item["Key"]
            for page in paginator.paginate(Bucket=bucket)
            for item in page.get("Contents", [])
        ]
    except (BotoCoreError, ClientError) as error:
        recorder.record("s3_list_failed", bucket=bucket, error=str(error))
        raise
    recorder.record("s3_list_succeeded", bucket=bucket, keys=keys)
    print(f"Objects in s3://{bucket}/ ({region}):")
    for key in keys:
        print(f"  {key}")

    recorder.record(
        "s3_download_started",
        bucket=bucket,
        object_key=object_key,
        filename=download.name,
    )
    try:
        s3_client.download_file(bucket, object_key, str(download))
    except (BotoCoreError, ClientError, OSError) as error:
        recorder.record(
            "s3_download_failed",
            bucket=bucket,
            object_key=object_key,
            filename=download.name,
            error=str(error),
        )
        raise
    recorder.record(
        "s3_download_succeeded",
        bucket=bucket,
        object_key=object_key,
        filename=download.name,
    )
    print(f"Downloaded s3://{bucket}/{object_key} to {download}")


def main():
    config = load_lua_config(Path(__file__).with_name("s3_config.lua"))
    s3_client = boto3.client("s3", region_name=str(config["region"]))
    with EventRecorder() as recorder:
        run_workflow(config, recorder, s3_client, Path(__file__).parent)


if __name__ == "__main__":
    main()
