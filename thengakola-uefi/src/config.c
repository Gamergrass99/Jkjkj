#include "config.h"

typedef struct {
    const uint8_t *data;
    size_t size;
} Slice;

static uint8_t lower_ascii(uint8_t c)
{
    return (c >= 'A' && c <= 'Z') ? (uint8_t)(c + ('a' - 'A')) : c;
}

static bool horizontal_space(uint8_t c)
{
    return c == ' ' || c == '\t';
}

static Slice trim(Slice value)
{
    while (value.size && horizontal_space(value.data[0])) {
        ++value.data;
        --value.size;
    }
    while (value.size && horizontal_space(value.data[value.size - 1])) {
        --value.size;
    }
    return value;
}

static bool equals_ascii(Slice value, const char *word)
{
    size_t i = 0;
    while (word[i] && i < value.size) {
        if (lower_ascii(value.data[i]) != lower_ascii((uint8_t)word[i])) {
            return false;
        }
        ++i;
    }
    return i == value.size && word[i] == '\0';
}

static void copy_string(char *destination, const char *source)
{
    while (*source) {
        *destination++ = *source++;
    }
    *destination = '\0';
}

void config_defaults(SplashConfig *config)
{
    copy_string(config->image_path, "assets/thengakola.png");
    copy_string(config->text, "This is thengakola....");
    config->character_delay_ms = 250;
    config->initial_delay_ms = 500;
    config->background_color = 0x000000;
    config->text_color = 0xFFFFFF;
}

static bool path_separator(uint8_t c)
{
    return c == '/' || c == '\\';
}

static bool path_character(uint8_t c)
{
    const uint8_t lower = lower_ascii(c);
    return (lower >= 'a' && lower <= 'z') || (c >= '0' && c <= '9')
        || c == '-' || c == '_' || c == '.';
}

static bool valid_path_component(Slice component)
{
    return component.size && !equals_ascii(component, ".") && !equals_ascii(component, "..")
        && component.data[component.size - 1] != '.';
}

static void parse_path(SplashConfig *config, Slice value)
{
    const size_t prefix_length = 6;
    const size_t extension_length = 4;
    if (value.size < prefix_length + 2 + extension_length
        || value.size >= SPLASH_IMAGE_PATH_SIZE
        || !equals_ascii((Slice){ value.data, prefix_length }, "assets")
        || !path_separator(value.data[prefix_length])) {
        return;
    }
    if (!equals_ascii((Slice){ value.data + value.size - extension_length, extension_length }, ".png")) {
        return;
    }

    size_t component_start = prefix_length + 1;
    for (size_t i = component_start; i < value.size; ++i) {
        const uint8_t c = value.data[i];
        if (path_separator(c)) {
            if (!valid_path_component((Slice){ value.data + component_start, i - component_start })) {
                return;
            }
            component_start = i + 1;
        } else if (!path_character(c)) {
            return;
        }
    }
    if (value.size - component_start <= extension_length) {
        return;
    }

    for (size_t i = 0; i < value.size; ++i) {
        config->image_path[i] = path_separator(value.data[i]) ? '/' : (char)value.data[i];
    }
    config->image_path[value.size] = '\0';
}

static void parse_text(SplashConfig *config, Slice value)
{
    if (value.size >= SPLASH_TEXT_SIZE) {
        return;
    }
    for (size_t i = 0; i < value.size; ++i) {
        if (value.data[i] < 0x20 || value.data[i] > 0x7E) {
            return;
        }
    }
    for (size_t i = 0; i < value.size; ++i) {
        config->text[i] = (char)value.data[i];
    }
    config->text[value.size] = '\0';
}

static void parse_delay(uint32_t *destination, Slice value)
{
    if (!value.size) {
        return;
    }
    uint32_t result = 0;
    for (size_t i = 0; i < value.size; ++i) {
        const uint8_t c = value.data[i];
        if (c < '0' || c > '9') {
            return;
        }
        result = result * 10 + (uint32_t)(c - '0');
        if (result > SPLASH_MAX_DELAY_MS) {
            return;
        }
    }
    *destination = result;
}

static int hex_digit(uint8_t c)
{
    if (c >= '0' && c <= '9') {
        return c - '0';
    }
    c = lower_ascii(c);
    return (c >= 'a' && c <= 'f') ? c - 'a' + 10 : -1;
}

static void parse_color(uint32_t *destination, Slice value)
{
    if (value.size == 7 && value.data[0] == '#') {
        ++value.data;
        --value.size;
    } else if (value.size == 8 && value.data[0] == '0' && lower_ascii(value.data[1]) == 'x') {
        value.data += 2;
        value.size -= 2;
    }
    if (value.size != 6) {
        return;
    }
    uint32_t color = 0;
    for (size_t i = 0; i < value.size; ++i) {
        const int digit = hex_digit(value.data[i]);
        if (digit < 0) {
            return;
        }
        color = (color << 4) | (uint32_t)digit;
    }
    *destination = color;
}

static void parse_line(SplashConfig *config, Slice line)
{
    line = trim(line);
    if (!line.size || line.data[0] == '#' || line.data[0] == ';') {
        return;
    }
    size_t separator = 0;
    while (separator < line.size && line.data[separator] != '=') {
        ++separator;
    }
    if (separator == line.size) {
        return;
    }
    const Slice key = trim((Slice){ line.data, separator });
    const Slice value = trim((Slice){ line.data + separator + 1, line.size - separator - 1 });

    if (equals_ascii(key, "image")) {
        parse_path(config, value);
    } else if (equals_ascii(key, "text")) {
        parse_text(config, value);
    } else if (equals_ascii(key, "character_delay_ms")) {
        parse_delay(&config->character_delay_ms, value);
    } else if (equals_ascii(key, "initial_delay_ms")) {
        parse_delay(&config->initial_delay_ms, value);
    } else if (equals_ascii(key, "background")) {
        parse_color(&config->background_color, value);
    } else if (equals_ascii(key, "text_color")) {
        parse_color(&config->text_color, value);
    }
}

void config_parse(SplashConfig *config, const uint8_t *bytes, size_t size)
{
    size_t line_start = 0;
    if (size >= 3 && bytes[0] == 0xEF && bytes[1] == 0xBB && bytes[2] == 0xBF) {
        line_start = 3;
    }
    for (size_t i = line_start; i < size; ++i) {
        if (bytes[i] == '\r' || bytes[i] == '\n') {
            parse_line(config, (Slice){ bytes + line_start, i - line_start });
            line_start = i + 1;
        }
    }
    if (line_start < size) {
        parse_line(config, (Slice){ bytes + line_start, size - line_start });
    }
}
