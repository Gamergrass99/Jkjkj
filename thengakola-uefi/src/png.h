#ifndef SPLASH_PNG_H
#define SPLASH_PNG_H

#include <stddef.h>
#include <stdint.h>

#define SPLASH_PNG_MAX_DIMENSION 4096u
#define SPLASH_PNG_MAX_PIXELS (4096u * 2304u)
#define SPLASH_PNG_MAX_BYTES (40u * 1024u * 1024u)

/* On success, pixels points to width * height straight-alpha RGBA8 pixels.
 * Release the pixels with splash_free. Outputs are zero on a decode failure. */
int decode_png(const uint8_t *data, size_t size, uint8_t **pixels,
               uint32_t *width, uint32_t *height);

#endif
