#include <math.h>
#include "mylib.h"

double add(double a, double b)
{
    return a + b;
}

int fibonacci(int n)
{
    if(n <= 1)
        return n;

    return fibonacci(n - 1) +
           fibonacci(n - 2);
}

double degrees_to_radians(double degrees)
{
    return degrees * M_PI / 180.0;
}

double circle_area(double radius)
{
    return M_PI * radius * radius;
}

double circle_circumference(double radius)
{
    return 2 * M_PI * radius;
}
