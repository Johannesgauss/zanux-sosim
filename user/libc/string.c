/* AI-generated: freestanding memory and C-string routines for Zanux Ring 3 libc. */

#include <string.h>
#include <stdint.h>

/* Copy n non-overlapping bytes from src to dst. */
void *memcpy(void *dst, const void *src, size_t n)
{
	uint8_t *d = (uint8_t *)dst;
	const uint8_t *s = (const uint8_t *)src;
	for (size_t i = 0; i < n; i++) d[i] = s[i];
	return dst;
}

/* Overlap-safe byte copy: forward when dst < src, backward when dst > src. */
void *memmove(void *dst, const void *src, size_t n)
{
	uint8_t *d = (uint8_t *)dst;
	const uint8_t *s = (const uint8_t *)src;
	if (d < s) {
		for (size_t i = 0; i < n; i++) d[i] = s[i];
	} else if (d > s) {
		for (size_t i = n; i > 0; i--) d[i - 1] = s[i - 1];
	}
	return dst;
}

void *memset(void *dst, int c, size_t n)
{
	uint8_t *d = (uint8_t *)dst;
	for (size_t i = 0; i < n; i++) d[i] = (uint8_t)c;
	return dst;
}

int memcmp(const void *a, const void *b, size_t n)
{
	const uint8_t *pa = (const uint8_t *)a;
	const uint8_t *pb = (const uint8_t *)b;
	for (size_t i = 0; i < n; i++) {
		if (pa[i] != pb[i]) return (int)pa[i] - (int)pb[i];
	}
	return 0;
}

/* Return length of NUL-terminated string s (0 if NULL). */
size_t strlen(const char *s)
{
	size_t n = 0;
	while (s && s[n]) n++;
	return n;
}

int strcmp(const char *a, const char *b)
{
	while (*a && *a == *b) { a++; b++; }
	return (int)(unsigned char)*a - (int)(unsigned char)*b;
}

int strncmp(const char *a, const char *b, size_t n)
{
	for (size_t i = 0; i < n; i++) {
		if (a[i] != b[i] || a[i] == '\0')
			return (int)(unsigned char)a[i] - (int)(unsigned char)b[i];
	}
	return 0;
}

char *strcpy(char *dst, const char *src)
{
	char *p = dst;
	while ((*p++ = *src++) != '\0') {}
	return dst;
}

char *strncpy(char *dst, const char *src, size_t n)
{
	size_t i = 0;
	for (; i < n && src[i] != '\0'; i++) dst[i] = src[i];
	for (; i < n; i++) dst[i] = '\0';
	return dst;
}
