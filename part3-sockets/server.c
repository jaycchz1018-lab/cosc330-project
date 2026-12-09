#include <arpa/inet.h>
#include <errno.h>
#include <netinet/in.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>

#define TRANSFER_PORT 5000
#define MAX_FILE_SIZE (10 * 1024 * 1024)
#define OUTPUT_FILE "received_file1.txt"

int main(void)
{
    int listen_fd;
    int client_fd;
    int reuse = 1;
    struct sockaddr_in address;
    FILE *output;
    char buffer[4096];
    size_t total = 0;

    listen_fd = socket(AF_INET, SOCK_STREAM, 0);
    if (listen_fd < 0) {
        perror("socket");
        return 1;
    }

    if (setsockopt(listen_fd, SOL_SOCKET, SO_REUSEADDR, &reuse, sizeof(reuse)) < 0) {
        perror("setsockopt");
        close(listen_fd);
        return 1;
    }

    memset(&address, 0, sizeof(address));
    address.sin_family = AF_INET;
    address.sin_port = htons(TRANSFER_PORT);
    address.sin_addr.s_addr = htonl(INADDR_LOOPBACK);

    if (bind(listen_fd, (struct sockaddr *)&address, sizeof(address)) < 0) {
        perror("bind");
        close(listen_fd);
        return 1;
    }

    if (listen(listen_fd, 1) < 0) {
        perror("listen");
        close(listen_fd);
        return 1;
    }

    printf("Listening on 127.0.0.1:%d...\n", TRANSFER_PORT);
    client_fd = accept(listen_fd, NULL, NULL);
    if (client_fd < 0) {
        perror("accept");
        close(listen_fd);
        return 1;
    }
    close(listen_fd);

    output = fopen(OUTPUT_FILE, "wb");
    if (output == NULL) {
        perror(OUTPUT_FILE);
        close(client_fd);
        return 1;
    }

    for (;;) {
        ssize_t received = recv(client_fd, buffer, sizeof(buffer), 0);

        if (received == 0) {
            break;
        }
        if (received < 0) {
            if (errno == EINTR) {
                continue;
            }
            perror("recv");
            fclose(output);
            close(client_fd);
            return 1;
        }

        if ((size_t)received > MAX_FILE_SIZE - total) {
            fprintf(stderr, "Transfer exceeds the %d-byte limit.\n", MAX_FILE_SIZE);
            fclose(output);
            close(client_fd);
            return 1;
        }
        if (fwrite(buffer, 1, (size_t)received, output) != (size_t)received) {
            perror("fwrite");
            fclose(output);
            close(client_fd);
            return 1;
        }
        total += (size_t)received;
    }

    if (fclose(output) != 0) {
        perror("fclose");
        close(client_fd);
        return 1;
    }
    close(client_fd);

    printf("Saved %zu bytes to %s\n", total, OUTPUT_FILE);
    return 0;
}
