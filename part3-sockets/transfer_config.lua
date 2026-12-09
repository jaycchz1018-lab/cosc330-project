return {
    bind_host = "0.0.0.0",
    server_host = os.getenv("TRANSFER_SERVER_HOST") or "127.0.0.1",
    port = tonumber(os.getenv("TRANSFER_PORT")) or 5000,
    input_file = "file1.txt",
    output_file = "received_file1.txt",
    max_file_size = 10 * 1024 * 1024,
}
