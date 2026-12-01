/* AI-generated: minimal freestanding memory and C-string declarations for Zanux Ring 3 libc. */

#ifndef ZANUX_LIBC_STRING_H
#define ZANUX_LIBC_STRING_H

#include <stddef.h>

/* Raw memory operations. */
void *memcpy(void *dst, const void *src, size_t n);
void *memmove(void *dst, const void *src, size_t n);
void *memset(void *dst, int c, size_t n);
int   memcmp(const void *a, const void *b, size_t n);

/* NUL-terminated string operations. */
size_t strlen(const char *s);
int    strcmp(const char *a, const char *b);
int    strncmp(const char *a, const char *b, size_t n);
char  *strcpy(char *dst, const char *src);
char  *strncpy(char *dst, const char *src, size_t n);

#endif // ZANUX_LIBC_STRING_H
