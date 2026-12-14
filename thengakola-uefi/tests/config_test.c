#include "../src/config.h"

#include <assert.h>
#include <stdio.h>
#include <string.h>

static void apply(SplashConfig *config, const char *settings)
{
    config_parse(config, (const uint8_t *)settings, strlen(settings));
}

static void verify_defaults(void)
{
    SplashConfig config;
    config_defaults(&config);
    config_parse(&config, NULL, 0);
    assert(strcmp(config.image_path, "assets/thengakola.png") == 0);
    assert(strcmp(config.text, "This is thengakola....") == 0);
    assert(config.character_delay_ms == 250);
    assert(config.initial_delay_ms == 500);
    assert(config.background_color == 0x000000);
    assert(config.text_color == 0xFFFFFF);
}

static void verify_valid_settings(void)
{
    SplashConfig config;
    config_defaults(&config);
    apply(&config,
        "\xef\xbb\xbf; settings\r\n"
        "  image = Assets\\Gallery\\Splash.PNG  \r"
        "Text = Hello #1 = Thengakola...!\n"
        "character_delay_ms = 0\n"
        "INITIAL_DELAY_MS=00025\n"
        "BACKGROUND=#Ab07fe\n"
        "TEXT_COLOR=0x123456\n");
    assert(strcmp(config.image_path, "Assets/Gallery/Splash.PNG") == 0);
    assert(strcmp(config.text, "Hello #1 = Thengakola...!") == 0);
    assert(config.character_delay_ms == 0);
    assert(config.initial_delay_ms == 25);
    assert(config.background_color == 0xAB07FE);
    assert(config.text_color == 0x123456);

    apply(&config, "TEXT=\n");
    assert(config.text[0] == '\0');
}

static void verify_invalid_settings(void)
{
    SplashConfig config;
    config_defaults(&config);
    const char *invalid_paths[] = {
        "../assets/other.png",
        "/assets/other.png",
        "\\assets\\other.png",
        "\\\\machine\\assets\\other.png",
        "C:\\assets\\other.png",
        "assets-other/other.png",
        "assets/folder/../other.png",
        "assets/folder/./other.png",
        "assets/folder/.. /other.png",
        "assets//other.png",
        "assets/folder./other.png",
        "assets/folder:other.png",
        "assets/.png",
        "assets/folder/.png",
        "assets/other.png.exe",
        "assets/other.jpeg"
    };
    for (size_t i = 0; i < sizeof(invalid_paths) / sizeof(invalid_paths[0]); ++i) {
        char line[160];
        snprintf(line, sizeof(line), "IMAGE=%s", invalid_paths[i]);
        apply(&config, line);
        assert(strcmp(config.image_path, "assets/thengakola.png") == 0);
    }
    apply(&config,
        "TEXT=Non-ASCII: \xc3\xa9\n"
        "TEXT=Embedded\tcontrol\n"
        "CHARACTER_DELAY_MS=-1\n"
        "INITIAL_DELAY_MS=60001\n"
        "BACKGROUND=00000g\n"
        "TEXT_COLOR=123\n");
    const uint8_t embedded_null[] = { 'T', 'E', 'X', 'T', '=', 'X', '\0', 'Y' };
    config_parse(&config, embedded_null, sizeof(embedded_null));
    assert(strcmp(config.text, "This is thengakola....") == 0);
    assert(config.character_delay_ms == 250);
    assert(config.initial_delay_ms == 500);
    assert(config.background_color == 0x000000);
    assert(config.text_color == 0xFFFFFF);
}

static void verify_field_sizes(void)
{
    SplashConfig config;
    config_defaults(&config);
    char line[5 + SPLASH_TEXT_SIZE + 1];
    memcpy(line, "TEXT=", 5);
    memset(line + 5, 'A', SPLASH_TEXT_SIZE);
    line[sizeof(line) - 1] = '\0';
    apply(&config, line);
    assert(strcmp(config.text, "This is thengakola....") == 0);
    line[sizeof(line) - 2] = '\0';
    apply(&config, line);
    assert(strlen(config.text) == SPLASH_TEXT_SIZE - 1);
}

int main(void)
{
    verify_defaults();
    verify_valid_settings();
    verify_invalid_settings();
    verify_field_sizes();
    puts("Configuration parser passed.");
    return 0;
}
