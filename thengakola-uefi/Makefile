CC ?= gcc
LD ?= ld
OBJCOPY ?= objcopy
PYTHON ?= python3
GNU_EFI_ROOT ?= /usr
GNU_EFI_INCLUDE ?= $(GNU_EFI_ROOT)/include/efi
GNU_EFI_LIB ?= $(patsubst %/,%,$(dir $(firstword $(wildcard $(GNU_EFI_ROOT)/lib/crt0-efi-x86_64.o $(GNU_EFI_ROOT)/lib64/crt0-efi-x86_64.o $(GNU_EFI_ROOT)/lib/x86_64-linux-gnu/crt0-efi-x86_64.o))))

EFI_CRT := $(GNU_EFI_LIB)/crt0-efi-x86_64.o
EFI_LINK := $(GNU_EFI_LIB)/elf_x86_64_efi.lds
EFI_CPPFLAGS := -I$(GNU_EFI_INCLUDE) -I$(GNU_EFI_INCLUDE)/x86_64 -DGNU_EFI_USE_MS_ABI
EFI_CFLAGS := -std=c11 -O2 -ffreestanding -fpic -fshort-wchar -fno-builtin -fno-stack-protector -fno-strict-aliasing -mno-red-zone -maccumulate-outgoing-args -Wall -Wextra
EFI_SECTIONS := -j .text -j .rodata -j .sdata -j .data -j .dynamic -j .dynsym -j .rel -j .rela -j .reloc

USB := THENGAKOLA_USB
EFI := $(USB)/EFI/BOOT/BOOTX64.EFI
SOURCES := $(sort $(wildcard src/*.c))
OBJECTS := $(patsubst src/%.c,build/%.o,$(SOURCES))
export SOURCE_DATE_EPOCH ?= 0

.PHONY: all check-toolchain verify test package preview clean
all: $(EFI)

check-toolchain:
	@test -f '$(GNU_EFI_INCLUDE)/efi.h' && test -f '$(EFI_CRT)' && test -f '$(EFI_LINK)' || \
	  { printf '%s\n' 'GNU-EFI headers or x64 startup files were not found. Install gnu-efi or set GNU_EFI_ROOT/GNU_EFI_LIB.' >&2; exit 1; }

build/%.o: src/%.c | check-toolchain
	@mkdir -p '$(@D)'
	$(CC) $(CPPFLAGS) $(EFI_CPPFLAGS) $(CFLAGS) $(EFI_CFLAGS) -MMD -MP -c '$<' -o '$@'

build/thengakola.so: $(OBJECTS) | check-toolchain
	$(LD) -nostdlib -znocombreloc -T '$(EFI_LINK)' -shared -Bsymbolic --no-undefined '$(EFI_CRT)' $(OBJECTS) -L'$(GNU_EFI_LIB)' -lefi -lgnuefi -o '$@'

$(EFI): build/thengakola.so Makefile
	@mkdir -p '$(@D)'
	$(OBJCOPY) $(EFI_SECTIONS) --target=efi-app-x86_64 '$<' '$@'

verify: $(EFI)
	$(PYTHON) tools/verify.py '$(EFI)' '$(USB)/assets/thengakola.png'

build/config_test: tests/config_test.c src/config.c src/config.h
	@mkdir -p '$(@D)'
	$(CC) -std=c11 -Wall -Wextra -Werror tests/config_test.c src/config.c -o '$@'

test: build/config_test
	./build/config_test
	$(PYTHON) tests/png_test.py

package: verify
	$(PYTHON) tools/release.py

preview: package
	$(PYTHON) tools/serve.py

clean:
	rm -rf build release
	rm -f '$(EFI)'

-include $(OBJECTS:.o=.d)
