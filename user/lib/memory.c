/* AI-generated: freestanding byte-level memory routines for Ring 3 user programs. */

#include <stddef.h>
#include <stdint.h>

/* Copy n non-overlapping bytes from src to dest. */
void *memcpy(void *restrict dest, const void *restrict src, size_t n)
{
	uint8_t *d = (uint8_t *)dest;
	const uint8_t *s = (const uint8_t *)src;
	for (size_t i = 0; i < n; i++)
		d[i] = s[i];
	return dest;
}

/* Fill n bytes at s with byte value c. */
void *memset(void *s, int c, size_t n)
{
	uint8_t *p = (uint8_t *)s;
	for (size_t i = 0; i < n; i++)
		p[i] = (uint8_t)c;
	return s;
}

/* Overlap-safe byte copy: copies forward when dest < src, backward when dest > src. */
void *memmove(void *dest, const void *src, size_t n)
{
	uint8_t *d = (uint8_t *)dest;
	const uint8_t *s = (const uint8_t *)src;
	if (d < s) {
		for (size_t i = 0; i < n; i++)
			d[i] = s[i];
	} else if (d > s) {
		for (size_t i = n; i > 0; i--)
			d[i - 1] = s[i - 1];
	}
	return dest;
}

/* Lexicographically compare n unsigned bytes; returns 0 if equal. */
int memcmp(const void *s1, const void *s2, size_t n)
{
	const uint8_t *a = (const uint8_t *)s1;
	const uint8_t *b = (const uint8_t *)s2;
	for (size_t i = 0; i < n; i++) {
		if (a[i] != b[i])
			return (int)a[i] - (int)b[i];
	}
	return 0;
}
