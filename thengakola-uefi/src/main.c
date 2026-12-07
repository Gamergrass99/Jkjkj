#include <efi.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include "config.h"
#include "font.h"
#include "png.h"

#define ESCAPE_SCAN 0x17
#define CONFIG_LIMIT 8192u
#define BLT_ROWS 12u
#define GLYPH_LIMIT 320u
#define DISPLAY_LIMIT 16384u
#define PICTURE_DURATION_MS 1500u
#define PICTURE_TICK_MS 10u
#define PICTURE_FPS 60u
#define CLOCK_SAMPLE_MS 20u
#define RESTART_DELAY_MS 3000u

typedef EFI_GRAPHICS_OUTPUT_BLT_PIXEL Pixel;

typedef struct {
    EFI_SYSTEM_TABLE *system;
    EFI_EVENT delay_event;
    EFI_GRAPHICS_OUTPUT_PROTOCOL *graphics;
    unsigned width;
    unsigned height;
    Pixel background;
    Pixel foreground;
} Display;

typedef struct {
    unsigned x, y, width, height;
} Rectangle;

typedef struct {
    unsigned first, end, width;
} TextLine;

typedef struct {
    TextLine lines[SPLASH_TEXT_SIZE];
    unsigned count, em, step, height;
} TextLayout;

static EFI_BOOT_SERVICES *boot;

void *splash_alloc(size_t bytes)
{
    void *buffer = NULL;
    if (bytes == 0 || EFI_ERROR(boot->AllocatePool(EfiLoaderData, bytes, &buffer)))
        return NULL;
    return buffer;
}

void splash_free(void *buffer)
{
    if (buffer != NULL)
        boot->FreePool(buffer);
}

static EFI_FILE_HANDLE open_application_volume(EFI_HANDLE application)
{
    EFI_GUID loaded_guid = EFI_LOADED_IMAGE_PROTOCOL_GUID;
    EFI_GUID filesystem_guid = EFI_SIMPLE_FILE_SYSTEM_PROTOCOL_GUID;
    EFI_LOADED_IMAGE_PROTOCOL *image = NULL;
    EFI_SIMPLE_FILE_SYSTEM_PROTOCOL *files = NULL;
    EFI_FILE_HANDLE root = NULL;
    if (EFI_ERROR(boot->HandleProtocol(application, &loaded_guid, (void **)&image))
        || image == NULL || image->DeviceHandle == NULL
        || EFI_ERROR(boot->HandleProtocol(image->DeviceHandle, &filesystem_guid, (void **)&files))
        || files == NULL || EFI_ERROR(files->OpenVolume(files, &root)))
        return NULL;
    return root;
}

static uint8_t *read_asset(EFI_FILE_HANDLE root, const char *path, size_t limit, size_t *length)
{
    CHAR16 filepath[SPLASH_IMAGE_PATH_SIZE + 1];
    EFI_FILE_HANDLE file = NULL;
    uint8_t *bytes = NULL;
    UINT64 size = 0;
    size_t count = 1;
    *length = 0;
    if (root == NULL)
        return NULL;

    filepath[0] = L'\\';
    while (*path && count < SPLASH_IMAGE_PATH_SIZE) {
        filepath[count++] = *path == '/' ? L'\\' : (CHAR16)(unsigned char)*path;
        ++path;
    }
    if (*path)
        return NULL;
    filepath[count] = 0;

    if (EFI_ERROR(root->Open(root, &file, filepath, EFI_FILE_MODE_READ, 0)) || file == NULL)
        return NULL;

    if (!EFI_ERROR(file->SetPosition(file, (UINT64)-1))
        && !EFI_ERROR(file->GetPosition(file, &size))
        && size > 0 && size <= limit
        && !EFI_ERROR(file->SetPosition(file, 0))) {
        bytes = splash_alloc((size_t)size);
        if (bytes != NULL) {
            UINTN received = (UINTN)size;
            if (!EFI_ERROR(file->Read(file, &received, bytes)) && received == size) {
                *length = received;
            } else {
                splash_free(bytes);
                bytes = NULL;
            }
        }
    }
    file->Close(file);
    return bytes;
}

static bool valid_mode(const EFI_GRAPHICS_OUTPUT_MODE_INFORMATION *mode)
{
    return mode != NULL
        && mode->HorizontalResolution >= 320 && mode->HorizontalResolution <= DISPLAY_LIMIT
        && mode->VerticalResolution >= 200 && mode->VerticalResolution <= DISPLAY_LIMIT;
}

static bool open_display(Display *display)
{
    EFI_GUID graphics_guid = EFI_GRAPHICS_OUTPUT_PROTOCOL_GUID;
    EFI_GRAPHICS_OUTPUT_PROTOCOL *graphics = NULL;
    if (EFI_ERROR(boot->HandleProtocol(display->system->ConsoleOutHandle, &graphics_guid,
                                       (void **)&graphics))
        && EFI_ERROR(boot->LocateProtocol(&graphics_guid, NULL, (void **)&graphics)))
        return false;
    if (graphics == NULL || graphics->Mode == NULL || graphics->Blt == NULL)
        return false;

    if (!valid_mode(graphics->Mode->Info)) {
        for (UINT32 index = 0; index < graphics->Mode->MaxMode; ++index) {
            EFI_GRAPHICS_OUTPUT_MODE_INFORMATION *mode = NULL;
            UINTN size = 0;
            if (EFI_ERROR(graphics->QueryMode(graphics, index, &size, &mode)))
                continue;
            bool supported = valid_mode(mode);
            if (mode != NULL)
                boot->FreePool(mode);
            if (supported && !EFI_ERROR(graphics->SetMode(graphics, index))
                && valid_mode(graphics->Mode->Info))
                break;
        }
    }
    if (!valid_mode(graphics->Mode->Info))
        return false;
    display->graphics = graphics;
    display->width = graphics->Mode->Info->HorizontalResolution;
    display->height = graphics->Mode->Info->VerticalResolution;
    return true;
}

static Pixel rgb(uint32_t value)
{
    return (Pixel){
        .Red = (uint8_t)(value >> 16),
        .Green = (uint8_t)(value >> 8),
        .Blue = (uint8_t)value,
        .Reserved = 0,
    };
}

static EFI_STATUS fill_background(const Display *display)
{
    Pixel background = display->background;
    EFI_GRAPHICS_OUTPUT_PROTOCOL *gop = display->graphics;
    return gop->Blt(gop, &background, EfiBltVideoFill, 0, 0, 0, 0,
                    display->width, display->height, 0);
}

static bool escape_pressed(EFI_SIMPLE_TEXT_IN_PROTOCOL *input)
{
    EFI_INPUT_KEY key;
    return input != NULL && !EFI_ERROR(input->ReadKeyStroke(input, &key))
        && key.ScanCode == ESCAPE_SCAN;
}

/* Return false when Esc was pressed. A firmware Stall is the timer failure fallback. */
static bool delay(const Display *display, uint32_t milliseconds)
{
    EFI_SIMPLE_TEXT_IN_PROTOCOL *input = display->system->ConIn;
    if (milliseconds == 0)
        return !escape_pressed(input);

    EFI_EVENT events[] = { display->delay_event, input ? input->WaitForKey : NULL };
    UINTN count = events[1] == NULL ? 1 : 2;
    if (events[0] != NULL
        && !EFI_ERROR(boot->SetTimer(events[0], TimerRelative, (UINT64)milliseconds * 10000))) {
        UINTN event_index = 0;
        while (!EFI_ERROR(boot->WaitForEvent(count, events, &event_index))) {
            if (event_index == 0)
                return true;
            if (escape_pressed(input)) {
                boot->SetTimer(events[0], TimerCancel, 0);
                return false;
            }
        }
        boot->SetTimer(events[0], TimerCancel, 0);
    }

    while (milliseconds > 0) {
        if (escape_pressed(input))
            return false;
        unsigned slice = milliseconds > 50 ? 50 : milliseconds;
        if (EFI_ERROR(boot->Stall((UINTN)slice * 1000)))
            return false;
        milliseconds -= slice;
    }
    return true;
}

static unsigned smaller(unsigned a, unsigned b)
{
    return a < b ? a : b;
}

static unsigned larger(unsigned a, unsigned b)
{
    return a > b ? a : b;
}

static unsigned line_advance(unsigned char byte, unsigned em)
{
    const Glyph *glyph = &glyphs[byte - 32];
    return larger(1, (glyph->advance * em + FONT_EM * 32) / (FONT_EM * 64));
}

static void layout_text(const char *text, unsigned max_width, unsigned em, TextLayout *layout)
{
    layout->count = 0;
    layout->em = em;
    layout->step = (em * (FONT_ASCENT + FONT_DESCENT) + FONT_EM - 1) / FONT_EM;
    unsigned first = 0;
    while (text[first]) {
        unsigned end = first;
        unsigned width = 0;
        unsigned last_space = first;
        unsigned width_before_space = 0;
        while (text[end]) {
            unsigned advance = line_advance((unsigned char)text[end], em);
            if (end > first && width + advance > max_width)
                break;
            if (text[end] == ' ') {
                last_space = end;
                width_before_space = width;
            }
            width += advance;
            ++end;
        }

        unsigned next = end;
        if (text[end] && last_space > first && text[end] != ' ') {
            end = last_space;
            width = width_before_space;
            next = last_space + 1;
        }
        layout->lines[layout->count++] = (TextLine){ first, end, width };
        first = next;
        while (text[first] == ' ')
            ++first;
    }
    layout->height = layout->count * layout->step;
}

static void fit_text(const Display *display, const char *text, TextLayout *layout)
{
    unsigned em = smaller(GLYPH_LIMIT / 2, larger(12, display->height * 38 / 1080));
    unsigned max_width = display->width * 90 / 100;
    for (;;) {
        layout_text(text, max_width, em, layout);
        if (layout->height <= display->height * 42 / 100 || em <= 8)
            break;
        --em;
    }
}

static Rectangle fit_picture(const Display *display, unsigned source_width,
                             unsigned source_height, unsigned reserved_height)
{
    unsigned max_width = display->width * 65 / 100;
    unsigned max_height = smaller(display->height * 60 / 100, display->height - reserved_height);
    unsigned width = max_width;
    unsigned height = (uint64_t)width * source_height / source_width;
    if (height > max_height) {
        height = max_height;
        width = (uint64_t)height * source_width / source_height;
    }
    width = larger(1, width);
    height = larger(1, height);
    return (Rectangle){ (display->width - width) / 2, 0, width, height };
}

static uint8_t blend(uint8_t foreground, uint8_t background, unsigned opacity)
{
    return (uint8_t)((foreground * opacity + background * (255 - opacity) + 127) / 255);
}

static void flatten_picture(uint8_t *rgba, unsigned width, unsigned height, Pixel background)
{
    size_t pixels = (size_t)width * height;
    for (size_t index = 0; index < pixels; ++index, rgba += 4) {
        unsigned alpha = rgba[3];
        if (alpha == 255)
            continue;
        rgba[0] = blend(rgba[0], background.Red, alpha);
        rgba[1] = blend(rgba[1], background.Green, alpha);
        rgba[2] = blend(rgba[2], background.Blue, alpha);
    }
}

/* Sample on pixel centers, with clamped edges and eight fractional bits. */
static unsigned sample_point(unsigned position, unsigned output, unsigned input)
{
    uint64_t position_scaled = ((uint64_t)(2 * position + 1) * input * 128) / output;
    if (position_scaled <= 128)
        return 0;
    return smaller((unsigned)(position_scaled - 128), (input - 1) * 256);
}

static uint8_t interpolate(unsigned a, unsigned b, unsigned fraction)
{
    return (uint8_t)((a * (256 - fraction) + b * fraction + 128) >> 8);
}

static Pixel picture_pixel(const uint8_t *rgba, unsigned width, unsigned height,
                           unsigned x, unsigned y)
{
    unsigned left = x >> 8;
    unsigned right = smaller(left + 1, width - 1);
    unsigned top = y >> 8;
    unsigned bottom = smaller(top + 1, height - 1);
    const uint8_t *tl = rgba + ((size_t)top * width + left) * 4;
    const uint8_t *tr = rgba + ((size_t)top * width + right) * 4;
    const uint8_t *bl = rgba + ((size_t)bottom * width + left) * 4;
    const uint8_t *br = rgba + ((size_t)bottom * width + right) * 4;
    uint8_t color[3];
    for (unsigned channel = 0; channel < 3; ++channel) {
        unsigned a = interpolate(tl[channel], tr[channel], x & 255);
        unsigned b = interpolate(bl[channel], br[channel], x & 255);
        color[channel] = interpolate(a, b, y & 255);
    }
    return (Pixel){ .Red = color[0], .Green = color[1], .Blue = color[2], .Reserved = 0 };
}

/* Draw the final image in strips if firmware cannot allocate the animation buffers. */
static bool draw_picture(const Display *display, Rectangle area, const uint8_t *rgba,
                         unsigned width, unsigned height)
{
    Pixel *strip = splash_alloc((size_t)area.width * BLT_ROWS * sizeof(Pixel));
    unsigned *samples = splash_alloc((size_t)area.width * sizeof(unsigned));
    bool success = strip != NULL && samples != NULL;
    EFI_GRAPHICS_OUTPUT_PROTOCOL *gop = display->graphics;
    if (success) {
        for (unsigned x = 0; x < area.width; ++x)
            samples[x] = sample_point(x, area.width, width);

        for (unsigned y = 0; y < area.height; y += BLT_ROWS) {
            unsigned rows = smaller(BLT_ROWS, area.height - y);
            for (unsigned row = 0; row < rows; ++row) {
                unsigned source_y = sample_point(y + row, area.height, height);
                for (unsigned x = 0; x < area.width; ++x)
                    strip[(size_t)row * area.width + x] =
                        picture_pixel(rgba, width, height, samples[x], source_y);
            }
            if (EFI_ERROR(gop->Blt(gop, strip, EfiBltBufferToVideo, 0, 0,
                                   area.x, area.y + y, area.width, rows, 0))) {
                success = false;
                break;
            }
        }
    }
    splash_free(samples);
    splash_free(strip);
    return success;
}

static uint64_t picture_progress(unsigned elapsed)
{
    /* Cubic ease-out with an exact integer endpoint. */
    uint64_t remaining = PICTURE_DURATION_MS - elapsed;
    return (uint64_t)PICTURE_DURATION_MS * PICTURE_DURATION_MS * PICTURE_DURATION_MS
        - remaining * remaining * remaining;
}

static EFI_STATUS picture_frame(const Display *display, Pixel *frame, const Pixel *picture,
                                Rectangle previous, Rectangle current, unsigned opacity)
{
    /* Only the union of the last and current footprints needs updating. */
    unsigned x = smaller(previous.x, current.x);
    unsigned y = smaller(previous.y, current.y);
    unsigned width = larger(previous.x, current.x) + current.width - x;
    unsigned height = larger(previous.y, current.y) + current.height - y;
    Pixel background = display->background;
    for (size_t index = 0; index < (size_t)width * height; ++index)
        frame[index] = background;

    for (unsigned row = 0; row < current.height; ++row) {
        Pixel *destination = frame + (size_t)(current.y - y + row) * width + current.x - x;
        if (opacity == 255) {
            boot->CopyMem(destination, (void *)picture, current.width * sizeof(Pixel));
        } else {
            for (unsigned column = 0; column < current.width; ++column) {
                Pixel pixel = picture[column];
                destination[column] = (Pixel){
                    .Red = blend(pixel.Red, background.Red, opacity),
                    .Green = blend(pixel.Green, background.Green, opacity),
                    .Blue = blend(pixel.Blue, background.Blue, opacity),
                    .Reserved = 0,
                };
            }
        }
        picture += current.width;
    }

    EFI_GRAPHICS_OUTPUT_PROTOCOL *gop = display->graphics;
    return gop->Blt(gop, frame, EfiBltBufferToVideo, 0, 0, x, y, width, height, 0);
}

static EFI_STATUS animate_picture(const Display *display, Rectangle area, uint8_t *rgba,
                                  unsigned width, unsigned height)
{
    if (!width || !height || !area.width || !area.height
        || area.width > display->width || area.height > display->height
        || area.x > display->width - area.width || area.y > display->height - area.height)
        return EFI_INVALID_PARAMETER;

    flatten_picture(rgba, width, height, display->background);
    EFI_EVENT tick = NULL;
    EFI_EVENT deadline = display->delay_event;
    Pixel *picture = NULL;
    Pixel *frame = NULL;
    unsigned *samples = NULL;
    EFI_STATUS result;
    bool show_still = true;

    if (deadline == NULL
        || EFI_ERROR(boot->CreateEvent(EVT_TIMER, TPL_APPLICATION, NULL, NULL, &tick)))
        goto cleanup;

    picture = splash_alloc((size_t)area.width * area.height * sizeof(Pixel));
    frame = splash_alloc((size_t)(area.x + area.width) * (area.y + area.height) * sizeof(Pixel));
    samples = splash_alloc((size_t)area.width * sizeof(unsigned));
    if (picture == NULL || frame == NULL || samples == NULL)
        goto cleanup;

    /* Scale once and retain the PNG's transparency against the solid background. */
    for (unsigned x = 0; x < area.width; ++x)
        samples[x] = sample_point(x, area.width, width);
    for (unsigned y = 0; y < area.height; ++y) {
        unsigned source_y = sample_point(y, area.height, height);
        for (unsigned x = 0; x < area.width; ++x)
            picture[(size_t)y * area.width + x] =
                picture_pixel(rgba, width, height, samples[x], source_y);
    }

    /* Firmware timer events can coalesce while GOP is busy. Use the x64 counter
       calibrated against UEFI Stall for progress, and a UEFI timer for the deadline. */
    uint64_t calibration_start = __builtin_ia32_rdtsc();
    EFI_STATUS calibration_status = boot->Stall(CLOCK_SAMPLE_MS * 1000u);
    uint64_t start = __builtin_ia32_rdtsc();
    uint64_t calibration = !EFI_ERROR(calibration_status) && start > calibration_start
        ? start - calibration_start : 0;
    if (EFI_ERROR(boot->SetTimer(deadline, TimerRelative, PICTURE_DURATION_MS * 10000ULL))
        || EFI_ERROR(boot->SetTimer(tick, TimerPeriodic, PICTURE_TICK_MS * 10000ULL)))
        goto cleanup;

    show_still = false;
    Rectangle previous = { 0, 0, area.width, area.height };
    const uint64_t full = picture_progress(PICTURE_DURATION_MS);
    EFI_EVENT events[] = { deadline, tick };
    unsigned elapsed = 0;
    unsigned last_frame = 0;
    for (;;) {
        UINTN index;
        result = boot->WaitForEvent(2, events, &index);
        if (EFI_ERROR(result) || index == 0)
            break;
        if (escape_pressed(display->system->ConIn)) {
            result = EFI_ABORTED;
            break;
        }
        uint64_t now = __builtin_ia32_rdtsc();
        uint64_t measured = calibration && now >= start
            ? (now - start) * CLOCK_SAMPLE_MS / calibration : elapsed + PICTURE_TICK_MS;
        if (measured > elapsed)
            elapsed = measured < PICTURE_DURATION_MS ? (unsigned)measured : PICTURE_DURATION_MS;
        unsigned next_frame = elapsed * PICTURE_FPS / 1000;
        if (next_frame == last_frame)
            continue;
        last_frame = next_frame;
        uint64_t progress = picture_progress(elapsed);
        Rectangle current = {
            (unsigned)((area.x * progress + full / 2) / full),
            (unsigned)((area.y * progress + full / 2) / full),
            area.width, area.height
        };
        unsigned opacity = (unsigned)((255 * progress + full / 2) / full);
        result = picture_frame(display, frame, picture, previous, current, opacity);
        if (EFI_ERROR(result))
            break;
        previous = current;
    }
    if (!EFI_ERROR(result))
        result = picture_frame(display, frame, picture, previous, area, 255);

cleanup:
    if (deadline != NULL)
        boot->SetTimer(deadline, TimerCancel, 0);
    if (tick != NULL)
        boot->CloseEvent(tick);
    splash_free(samples);
    splash_free(frame);
    splash_free(picture);
    if (show_still)
        result = draw_picture(display, area, rgba, width, height) ? EFI_SUCCESS : EFI_DEVICE_ERROR;
    return result;
}

static unsigned glyph_opacity(const Glyph *glyph, unsigned x, unsigned y)
{
    size_t stride = (glyph->width + 1) / 2;
    unsigned packed = glyph_alpha[glyph->offset + y * stride + x / 2];
    return (x % 2 == 0 ? packed >> 4 : packed & 15) * 17;
}

static unsigned glyph_filtered_opacity(const Glyph *glyph, unsigned x, unsigned y)
{
    unsigned x0 = x >> 8, y0 = y >> 8;
    unsigned x1 = smaller(x0 + 1, glyph->width - 1);
    unsigned y1 = smaller(y0 + 1, glyph->height - 1);
    unsigned top = interpolate(glyph_opacity(glyph, x0, y0), glyph_opacity(glyph, x1, y0), x & 255);
    unsigned bottom = interpolate(glyph_opacity(glyph, x0, y1), glyph_opacity(glyph, x1, y1), x & 255);
    return interpolate(top, bottom, y & 255);
}

/* Never clear adjacent glyph rectangles. A glyph can overhang its advance. */
static bool draw_glyph(const Display *display, Pixel *row, unsigned char byte,
                       unsigned x, unsigned baseline, unsigned em)
{
    const Glyph *glyph = &glyphs[byte - 32];
    if (!glyph->width || !glyph->height)
        return true;
    unsigned width = (glyph->width * em + FONT_EM - 1) / FONT_EM;
    unsigned height = (glyph->height * em + FONT_EM - 1) / FONT_EM;
    int left = (int)x + glyph->left * (int)em / FONT_EM;
    int top = (int)baseline + glyph->top * (int)em / FONT_EM;
    if (width > GLYPH_LIMIT || left < 0 || top < 0
        || (unsigned)left + width > display->width
        || (unsigned)top + height > display->height)
        return true;

    EFI_GRAPHICS_OUTPUT_PROTOCOL *gop = display->graphics;
    if (EFI_ERROR(gop->Blt(gop, row, EfiBltVideoToBltBuffer, left, top, 0, 0, width, height, 0))) {
        for (size_t i = 0; i < (size_t)width * height; ++i)
            row[i] = display->background;
    }
    Pixel foreground = display->foreground;
    for (unsigned iy = 0; iy < height; ++iy) {
        unsigned sy = sample_point(iy, height, glyph->height);
        for (unsigned ix = 0; ix < width; ++ix) {
            unsigned sx = sample_point(ix, width, glyph->width);
            unsigned opacity = glyph_filtered_opacity(glyph, sx, sy);
            Pixel *pixel = &row[(size_t)iy * width + ix];
            pixel->Red = blend(foreground.Red, pixel->Red, opacity);
            pixel->Green = blend(foreground.Green, pixel->Green, opacity);
            pixel->Blue = blend(foreground.Blue, pixel->Blue, opacity);
            pixel->Reserved = 0;
        }
    }
    return !EFI_ERROR(gop->Blt(gop, row, EfiBltBufferToVideo, 0, 0, left, top, width, height, 0));
}

static bool render_text(const Display *display, const char *text, uint32_t interval,
                        const TextLayout *layout, unsigned y)
{
    if (!layout->count)
        return true;
    unsigned dimension = layout->em * 2;
    Pixel *stamp = splash_alloc((size_t)dimension * dimension * sizeof(Pixel));
    if (stamp == NULL)
        return true;

    bool complete = true;
    unsigned last_position = 0;
    for (unsigned line = 0; line < layout->count && complete; ++line) {
        const TextLine *current = &layout->lines[line];
        unsigned cursor = (display->width - current->width) / 2;
        unsigned baseline = y + line * layout->step + FONT_ASCENT * layout->em / FONT_EM;
        for (unsigned i = current->first; i < current->end; ++i) {
            while (interval && last_position <= i && complete) {
                complete = delay(display, interval);
                ++last_position;
            }
            if (!complete)
                break;
            unsigned char byte = (unsigned char)text[i];
            if (!draw_glyph(display, stamp, byte, cursor, baseline, layout->em)) {
                complete = false;
                break;
            }
            cursor += line_advance(byte, layout->em);
        }
    }
    splash_free(stamp);
    return complete;
}

EFI_STATUS efi_main(EFI_HANDLE image_handle, EFI_SYSTEM_TABLE *system_table)
{
    if (system_table == NULL || system_table->BootServices == NULL)
        return EFI_UNSUPPORTED;
    boot = system_table->BootServices;
    Display display = { .system = system_table };
    if (!open_display(&display))
        return EFI_UNSUPPORTED;

    EFI_SIMPLE_TEXT_OUT_PROTOCOL *console = system_table->ConOut;
    BOOLEAN cursor_visible = console != NULL && console->Mode != NULL && console->Mode->CursorVisible;
    if (console != NULL)
        console->EnableCursor(console, FALSE);

    SplashConfig config;
    config_defaults(&config);
    display.background = rgb(config.background_color);
    EFI_STATUS result = fill_background(&display);
    if (EFI_ERROR(result))
        goto done;

    EFI_FILE_HANDLE root = open_application_volume(image_handle);
    size_t length = 0;
    uint8_t *data = read_asset(root, "config/settings.ini", CONFIG_LIMIT, &length);
    if (data != NULL) {
        config_parse(&config, data, length);
        splash_free(data);
    }
    display.background = rgb(config.background_color);
    display.foreground = rgb(config.text_color);
    if (config.background_color != 0) {
        result = fill_background(&display);
        if (EFI_ERROR(result)) {
            if (root != NULL)
                root->Close(root);
            goto done;
        }
    }

    boot->CreateEvent(EVT_TIMER, TPL_APPLICATION, NULL, NULL, &display.delay_event);
    if (!delay(&display, config.initial_delay_ms)) {
        if (root != NULL)
            root->Close(root);
        goto done;
    }

    uint8_t *rgba = NULL;
    uint32_t width = 0, height = 0;
    data = read_asset(root, config.image_path, SPLASH_PNG_MAX_BYTES, &length);
    if (root != NULL)
        root->Close(root);
    if (data != NULL) {
        decode_png(data, length, &rgba, &width, &height);
        splash_free(data);
    }

    TextLayout text_layout;
    fit_text(&display, config.text, &text_layout);
    unsigned text_y = (display.height - text_layout.height) / 2;
    if (rgba != NULL) {
        unsigned gap = text_layout.count ? larger(8, display.height * 34 / 1080) : 0;
        Rectangle area = fit_picture(&display, width, height, text_layout.height + gap);
        area.y = (display.height - area.height - gap - text_layout.height) / 2;
        EFI_STATUS picture_status = animate_picture(&display, area, rgba, width, height);
        splash_free(rgba);
        if (picture_status == EFI_ABORTED)
            goto done;
        if (!EFI_ERROR(picture_status)) {
            text_y = area.y + area.height + gap;
        } else {
            result = fill_background(&display);
            if (EFI_ERROR(result))
                goto done;
        }
    }
    if (!render_text(&display, config.text, config.character_delay_ms, &text_layout, text_y)
        || !delay(&display, RESTART_DELAY_MS))
        goto done;

    result = EFI_UNSUPPORTED;
    if (system_table->RuntimeServices != NULL && system_table->RuntimeServices->ResetSystem != NULL) {
        if (display.delay_event != NULL) {
            boot->CloseEvent(display.delay_event);
            display.delay_event = NULL;
        }
        system_table->RuntimeServices->ResetSystem(EfiResetWarm, EFI_SUCCESS, 0, NULL);
        result = EFI_DEVICE_ERROR;
    }

done:
    if (display.delay_event != NULL)
        boot->CloseEvent(display.delay_event);
    if (console != NULL)
        console->EnableCursor(console, cursor_visible);
    return result;
}
