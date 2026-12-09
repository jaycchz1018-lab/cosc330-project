return {
    bucket = os.getenv("S3_BUCKET") or "",
    region = os.getenv("AWS_REGION") or "us-east-1",
    object_key = "output.txt",
    source_file = "output.txt",
    download_file = "downloaded_output.txt",
}
