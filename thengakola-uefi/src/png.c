#include "png.h"

#include <string.h>

void *splash_alloc(size_t size);
void splash_free(void *pointer);

/* A valid 4096x2304 RGBA16 source needs at most 72 MiB before conversion.
 * The decoder doubles its temporary buffer when Adam7 filtering adds rows. */
#define PNG_MAX_ALLOCATION (160u * 1024u * 1024u)

static void *png_allocate(size_t size)
{
    if (size == 0 || size > PNG_MAX_ALLOCATION) {
        return NULL;
    }
    return splash_alloc(size);
}

static void png_release(void *pointer)
{
    if (pointer != NULL) {
        splash_free(pointer);
    }
}

static void *png_resize(void *pointer, size_t old_size, size_t new_size)
{
    void *replacement = png_allocate(new_size);
    if (replacement == NULL) {
        return NULL;
    }
    if (pointer != NULL) {
        size_t preserved = old_size < new_size ? old_size : new_size;
        memcpy(replacement, pointer, preserved);
        png_release(pointer);
    }
    return replacement;
}

#define STBI_ONLY_PNG
#define STBI_NO_STDIO
#define STBI_NO_LINEAR
#define STBI_NO_SIMD
#define STBI_NO_THREAD_LOCALS
#define STBI_MAX_DIMENSIONS SPLASH_PNG_MAX_DIMENSION
#define STBI_MALLOC(size) png_allocate(size)
#define STBI_REALLOC_SIZED(pointer, old_size, new_size) png_resize(pointer, old_size, new_size)
#define STBI_FREE(pointer) png_release(pointer)
#define STBI_ASSERT(expression) ((void)sizeof(expression))
#define STBIDEF __attribute__((visibility("hidden")))
#define STB_IMAGE_IMPLEMENTATION
/* stb_image includes entry points for callers this application does not use. */
#pragma GCC diagnostic push
#pragma GCC diagnostic ignored "-Wunused-function"
#pragma GCC diagnostic ignored "-Wunused-parameter"
#include "vendor/stb_image.h"
#pragma GCC diagnostic pop

static uint32_t read_be32(const uint8_t *bytes)
{
    return ((uint32_t)bytes[0] << 24) | ((uint32_t)bytes[1] << 16)
           | ((uint32_t)bytes[2] << 8) | bytes[3];
}

static void build_crc_table(uint32_t table[256])
{
    for (uint32_t i = 0; i < 256; ++i) {
        uint32_t crc = i;
        for (unsigned bit = 0; bit < 8; ++bit) {
            crc = (crc >> 1) ^ (0xedb88320u & (0u - (crc & 1u)));
        }
        table[i] = crc;
    }
}

static uint32_t chunk_crc(const uint32_t table[256], const uint8_t *bytes, size_t size)
{
    uint32_t crc = 0xffffffffu;
    for (size_t i = 0; i < size; ++i) {
        crc = (crc >> 8) ^ table[(crc ^ bytes[i]) & 0xffu];
    }
    return crc ^ 0xffffffffu;
}

static int validate_chunks(const uint8_t *data, size_t size)
{
    static const uint8_t signature[] = {137, 80, 78, 71, 13, 10, 26, 10};
    const uint32_t ihdr = 0x49484452u;
    const uint32_t idat = 0x49444154u;
    const uint32_t iend = 0x49454e44u;
    if (data == NULL || size < 45 || size > SPLASH_PNG_MAX_BYTES) {
        return 0;
    }
    for (size_t i = 0; i < sizeof(signature); ++i) {
        if (data[i] != signature[i]) {
            return 0;
        }
    }
    if (read_be32(data + 8) != 13 || read_be32(data + 12) != ihdr) {
        return 0;
    }
    uint32_t width = read_be32(data + 16);
    uint32_t height = read_be32(data + 20);
    if (width == 0 || height == 0 || width > SPLASH_PNG_MAX_DIMENSION
        || height > SPLASH_PNG_MAX_DIMENSION || width * height > SPLASH_PNG_MAX_PIXELS) {
        return 0;
    }

    uint32_t table[256];
    build_crc_table(table);
    int has_pixels = 0;
    size_t offset = sizeof(signature);
    while (size - offset >= 12) {
        uint32_t length = read_be32(data + offset);
        uint32_t type = read_be32(data + offset + 4);
        if (length > size - offset - 12) {
            return 0;
        }
        uint32_t expected = read_be32(data + offset + 8 + length);
        if (chunk_crc(table, data + offset + 4, 4u + length) != expected) {
            return 0;
        }
        if (type == idat && length > 0) {
            has_pixels = 1;
        }
        offset += 12u + length;
        if (type == iend) {
            return length == 0 && has_pixels && offset == size;
        }
    }
    return 0;
}

int decode_png(const uint8_t *data, size_t size, uint8_t **pixels,
               uint32_t *width, uint32_t *height)
{
    if (pixels == NULL || width == NULL || height == NULL) {
        return 0;
    }
    *pixels = NULL;
    *width = 0;
    *height = 0;
    if (!validate_chunks(data, size)) {
        return 0;
    }

    int decoded_width;
    int decoded_height;
    uint8_t *decoded = stbi_load_from_memory(data, (int)size, &decoded_width,
                                             &decoded_height, NULL, STBI_rgb_alpha);
    if (decoded == NULL) {
        return 0;
    }
    *pixels = decoded;
    *width = (uint32_t)decoded_width;
    *height = (uint32_t)decoded_height;
    return 1;
}
