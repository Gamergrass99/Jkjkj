#ifndef THENGAKOLA_CONFIG_H
#define THENGAKOLA_CONFIG_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

enum {
    SPLASH_IMAGE_PATH_SIZE = 128,
    SPLASH_TEXT_SIZE = 160,
    SPLASH_MAX_DELAY_MS = 60000
};

typedef struct {
    char image_path[SPLASH_IMAGE_PATH_SIZE];
    char text[SPLASH_TEXT_SIZE];
    uint32_t character_delay_ms;
    uint32_t initial_delay_ms;
    uint32_t background_color;
    uint32_t text_color;
} SplashConfig;

void config_defaults(SplashConfig *config);

/* Apply recognized valid settings over the supplied defaults. */
void config_parse(SplashConfig *config, const uint8_t *bytes, size_t size);

#endif
