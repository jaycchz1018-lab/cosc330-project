#include <arpa/inet.h>
#include <errno.h>
#include <netinet/in.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>

#define TRANSFER_PORT 5000
#define MAX_FILE_SIZE (10 * 1024 * 1024)
#define INPUT_FILE "file1.txt"

int main(void)
{
    int socket_fd;
    struct sockaddr_in server_address;
    FILE *input;
    char buffer[4096];
    size_t total = 0;

    input = fopen(INPUT_FILE, "rb");
    if (input == NULL) {
        perror(INPUT_FILE);
        return 1;
    }

    socket_fd = socket(AF_INET, SOCK_STREAM, 0);
    if (socket_fd < 0) {
        perror("socket");
        fclose(input);
        return 1;
    }

    memset(&server_address, 0, sizeof(server_address));
    server_address.sin_family = AF_INET;
    server_address.sin_port = htons(TRANSFER_PORT);
    if (inet_pton(AF_INET, "127.0.0.1", &server_address.sin_addr) != 1) {
        fprintf(stderr, "Invalid server address.\n");
        close(socket_fd);
        fclose(input);
        return 1;
    }

    if (connect(socket_fd, (struct sockaddr *)&server_address, sizeof(server_address)) < 0) {
        perror("connect");
        close(socket_fd);
        fclose(input);
        return 1;
    }

    signal(SIGPIPE, SIG_IGN);
    while (!feof(input)) {
        size_t count = fread(buffer, 1, sizeof(buffer), input);
        size_t sent = 0;

        if (ferror(input)) {
            perror("fread");
            close(socket_fd);
            fclose(input);
            return 1;
        }
        if (count > MAX_FILE_SIZE - total) {
            fprintf(stderr, "File exceeds the %d-byte limit.\n", MAX_FILE_SIZE);
            close(socket_fd);
            fclose(input);
            return 1;
        }

        while (sent < count) {
            ssize_t result = send(socket_fd, buffer + sent, count - sent, 0);

            if (result < 0) {
                if (errno == EINTR) {
                    continue;
                }
                perror("send");
                close(socket_fd);
                fclose(input);
                return 1;
            }
            if (result == 0) {
                fprintf(stderr, "Connection closed before the file was sent.\n");
                close(socket_fd);
                fclose(input);
                return 1;
            }
            sent += (size_t)result;
        }
        total += count;
    }

    fclose(input);
    close(socket_fd);
    printf("Sent %zu bytes from %s\n", total, INPUT_FILE);
    return 0;
}
