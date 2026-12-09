PYTHON ?= python3
CC = gcc
CFLAGS ?= -Wall -Wextra -fPIC

.PHONY: all clean help add calculator menu

all: libmylib.a libmylib.so shell

mylib.o: mylib.c mylib.h
	$(CC) $(CFLAGS) -c mylib.c -o mylib.o

libmylib.a: mylib.o
	ar rcs libmylib.a mylib.o

libmylib.so: mylib.o
	$(CC) -shared -o libmylib.so mylib.o

shell: shell.c mylib.h libmylib.so
	$(CC) shell.c -L. -lmylib -Wl,-rpath,'$$ORIGIN' -o shell

clean:
	rm -f *.o *.a *.so shell

help:
	@echo "Run a homework program with:"
	@echo "  make add        - add two numbers repeatedly"
	@echo "  make calculator - add, subtract, or multiply"
	@echo "  make menu       - calculator plus directory listing"
	@echo "  make            - build the COSC330 C shell and libraries"

add:
	$(PYTHON) add_shell.py

calculator:
	$(PYTHON) calculator.py

menu:
	$(PYTHON) calculator_ls.py
