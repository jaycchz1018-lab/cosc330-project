#include <errno.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <unistd.h>
#include "mylib.h"

#define DEFAULT_SERVICE_SOCKET "/run/cosc330-menu/menu.sock"
#define RESPONSE_SIZE 256

static void discard_line(void)
{
    int character;

    while ((character = getchar()) != '\n' && character != EOF)
    {
    }
}

static int send_all(int socket_fd, const char *data, size_t length)
{
    size_t sent = 0;

    while (sent < length)
    {
        ssize_t result = send(socket_fd, data + sent, length - sent, 0);

        if (result < 0)
        {
            if (errno == EINTR)
            {
                continue;
            }
            return -1;
        }
        if (result == 0)
        {
            errno = EPIPE;
            return -1;
        }
        sent += (size_t)result;
    }
    return 0;
}

static void notify_local_mode(const char *socket_path)
{
    static int already_notified;

    if (!already_notified)
    {
        fprintf(
            stderr,
            "Systemd backend unavailable at %s; using local calculations. "
            "These results will not be recorded in Neo4j. Start it with "
            "'sudo systemctl start myshell.service' to enable monitoring.\n",
            socket_path
        );
        already_notified = 1;
    }
}

static int request_service(const char *request, char *response, size_t capacity)
{
    const char *socket_path = getenv("COSC330_SERVICE_SOCKET");
    struct sockaddr_un address;
    size_t path_length;
    size_t request_length;
    size_t received = 0;
    int socket_fd;

    if (socket_path == NULL || socket_path[0] == '\0')
    {
        socket_path = DEFAULT_SERVICE_SOCKET;
    }
    path_length = strlen(socket_path);
    if (path_length >= sizeof(address.sun_path))
    {
        fprintf(stderr, "Service socket path is too long.\n");
        return -1;
    }

    socket_fd = socket(AF_UNIX, SOCK_STREAM, 0);
    if (socket_fd < 0)
    {
        perror("socket");
        return -1;
    }

    memset(&address, 0, sizeof(address));
    address.sun_family = AF_UNIX;
    memcpy(address.sun_path, socket_path, path_length + 1);
    if (connect(socket_fd, (struct sockaddr *)&address, sizeof(address)) < 0)
    {
        int connection_error = errno;

        if (connection_error == ENOENT || connection_error == ECONNREFUSED)
        {
            close(socket_fd);
            notify_local_mode(socket_path);
            return 1;
        }
        perror("Connect to COSC330 systemd service");
        close(socket_fd);
        return -1;
    }

    request_length = strlen(request);
    if (send_all(socket_fd, request, request_length) < 0)
    {
        perror("Send request to COSC330 systemd service");
        close(socket_fd);
        return -1;
    }

    while (received < capacity - 1)
    {
        ssize_t result = recv(
            socket_fd,
            response + received,
            capacity - received - 1,
            0
        );
        size_t index;

        if (result < 0)
        {
            if (errno == EINTR)
            {
                continue;
            }
            perror("Receive from COSC330 systemd service");
            close(socket_fd);
            return -1;
        }
        if (result == 0)
        {
            break;
        }

        for (index = 0; index < (size_t)result; index++)
        {
            if (response[received + index] == '\n')
            {
                response[received + index] = '\0';
                close(socket_fd);
                return 0;
            }
        }
        received += (size_t)result;
    }

    response[received] = '\0';
    close(socket_fd);
    fprintf(stderr, "Service returned an incomplete or oversized response.\n");
    return -1;
}

static int service_succeeded(const char *response)
{
    if (strncmp(response, "OK|", 3) == 0)
    {
        return 1;
    }
    if (strncmp(response, "ERR|", 4) == 0)
    {
        printf("Service error: %s\n", response + 4);
    }
    else
    {
        printf("Invalid response from the systemd service.\n");
    }
    return 0;
}

static int read_double(double *value)
{
    if (scanf("%lf", value) == 1)
    {
        return 1;
    }
    if (feof(stdin))
    {
        return 0;
    }
    fprintf(stderr, "Please enter a valid number.\n");
    discard_line();
    return -1;
}

int main(void)
{
    int choice;

    signal(SIGPIPE, SIG_IGN);

    while (1)
    {
        printf("\n==== COSC330 Shell ====\n");
        printf("1. Add\n");
        printf("2. Fibonacci\n");
        printf("3. Degrees to Radians\n");
        printf("4. Circle Info\n");
        printf("5. Exit\n");
        printf("Choice: ");
        fflush(stdout);

        if (scanf("%d", &choice) != 1)
        {
            if (feof(stdin))
            {
                break;
            }
            fprintf(stderr, "Please enter a menu number.\n");
            discard_line();
            continue;
        }

        if (choice == 1)
        {
            double left;
            double right;
            char request[128];
            char response[RESPONSE_SIZE];
            double result;
            int first_input;
            int second_input;
            int service_status;

            printf("Enter two numbers: ");
            fflush(stdout);
            first_input = read_double(&left);
            if (first_input == 0)
            {
                break;
            }
            if (first_input < 0)
            {
                continue;
            }
            second_input = read_double(&right);
            if (second_input == 0)
            {
                break;
            }
            if (second_input < 0)
            {
                continue;
            }
            snprintf(request, sizeof(request), "add|%.17g|%.17g\n", left, right);
            service_status = request_service(request, response, sizeof(response));
            if (service_status == 1)
            {
                printf("Result = %.2f\n", add(left, right));
            }
            else if (service_status == 0 &&
                service_succeeded(response))
            {
                if (sscanf(response + 3, "%lf", &result) == 1)
                {
                    printf("Result = %.2f\n", result);
                }
                else
                {
                    printf("Invalid result from the systemd service.\n");
                }
            }
        }
        else if (choice == 2)
        {
            int n;
            int result;
            char request[64];
            char response[RESPONSE_SIZE];
            int service_status;

            printf("Enter n (0-46): ");
            fflush(stdout);
            if (scanf("%d", &n) != 1)
            {
                if (feof(stdin))
                {
                    break;
                }
                fprintf(stderr, "Please enter a whole number.\n");
                discard_line();
                continue;
            }
            if (n < 0 || n > 46)
            {
                printf("n must be between 0 and 46.\n");
                continue;
            }
            snprintf(request, sizeof(request), "fibonacci|%d\n", n);
            service_status = request_service(request, response, sizeof(response));
            if (service_status == 1)
            {
                printf("Fib = %d\n", fibonacci(n));
            }
            else if (service_status == 0 &&
                service_succeeded(response))
            {
                if (sscanf(response + 3, "%d", &result) == 1)
                {
                    printf("Fib = %d\n", result);
                }
                else
                {
                    printf("Invalid result from the systemd service.\n");
                }
            }
        }
        else if (choice == 3)
        {
            double degrees;
            double radians;
            char request[128];
            char response[RESPONSE_SIZE];
            int input;
            int service_status;

            printf("Degrees: ");
            fflush(stdout);
            input = read_double(&degrees);
            if (input == 0)
            {
                break;
            }
            if (input < 0)
            {
                continue;
            }
            snprintf(request, sizeof(request), "degrees_to_radians|%.17g\n", degrees);
            service_status = request_service(request, response, sizeof(response));
            if (service_status == 1)
            {
                printf("Radians = %.4f\n", degrees_to_radians(degrees));
            }
            else if (service_status == 0 &&
                service_succeeded(response))
            {
                if (sscanf(response + 3, "%lf", &radians) == 1)
                {
                    printf("Radians = %.4f\n", radians);
                }
                else
                {
                    printf("Invalid result from the systemd service.\n");
                }
            }
        }
        else if (choice == 4)
        {
            double radius;
            double area;
            double circumference;
            char request[128];
            char response[RESPONSE_SIZE];
            int input;
            int service_status;

            printf("Radius: ");
            fflush(stdout);
            input = read_double(&radius);
            if (input == 0)
            {
                break;
            }
            if (input < 0)
            {
                continue;
            }
            snprintf(request, sizeof(request), "circle|%.17g\n", radius);
            service_status = request_service(request, response, sizeof(response));
            if (service_status == 1)
            {
                printf("Area = %.2f\n", circle_area(radius));
                printf("Circumference = %.2f\n", circle_circumference(radius));
            }
            else if (service_status == 0 &&
                service_succeeded(response))
            {
                if (sscanf(response + 3, "%lf|%lf", &area, &circumference) == 2)
                {
                    printf("Area = %.2f\n", area);
                    printf("Circumference = %.2f\n", circumference);
                }
                else
                {
                    printf("Invalid result from the systemd service.\n");
                }
            }
        }
        else if (choice == 5)
        {
            break;
        }
        else
        {
            printf("Invalid choice. Select 1-5.\n");
        }
    }

    return 0;
}
