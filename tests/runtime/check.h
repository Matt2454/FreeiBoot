#ifndef RUNTIME_TEST_CHECK_H
#define RUNTIME_TEST_CHECK_H

int printf(const char *format, ...);

#define CHECK(expression) do { \
	if(!(expression)) { \
		printf("%s:%d: %s\n", __FILE__, __LINE__, #expression); \
		return 1; \
	} \
} while(0)

#endif
