/* Runs an Atari without a window until a file says it is done, or time is up.
   Usage: judge FRAMES OUTFILE [emulator arguments...]
   At the end it prints the text screen, for programs that only draw. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "libatari800.h"

static int finished(const char *name)
{
	static char text[200000];
	FILE *f = fopen(name, "rb");
	size_t n;
	if (!f)
		return 0;
	n = fread(text, 1, sizeof text - 1, f);
	fclose(f);
	text[n] = 0;
	if (n < 5)
		return 0;
	return strstr(text, "[END]") != NULL || strstr(text, "[ERROR ") != NULL;
}

int main(int argc, char **argv)
{
	input_template_t input;
	int frames = atoi(argv[1]), i, x, y;
	const char *out = argv[2];
	UBYTE *memory;
	int screen;
	libatari800_init(argc - 3, argv + 3);
	libatari800_clear_input_array(&input);
	{
		/* type the commands, as a person would */
		const char *keys = "ENTER \"H1:P.LST\"\nRUN\n";
		int k;
		for (i = 0; i < 120; i++)
			libatari800_next_frame(&input);
		for (k = 0; keys[k]; k++) {
			if (keys[k] == '\n')
				input.keycode = 12; /* RETURN */
			else
				input.keychar = keys[k];
			for (i = 0; i < 3; i++)
				libatari800_next_frame(&input);
			libatari800_clear_input_array(&input);
			for (i = 0; i < (keys[k] == '\n' ? atoi(getenv("LOADING") ? getenv("LOADING") : "120") : 3); i++)
				libatari800_next_frame(&input);
		}
	}
	for (i = 0; i < frames; i++) {
		libatari800_next_frame(&input);
		if (i % 30 == 29 && finished(out)) {
			int j;
			for (j = 0; j < 30; j++)
				libatari800_next_frame(&input);
			break;
		}
	}
	memory = libatari800_get_main_memory_ptr();
	screen = memory[88] + 256 * memory[89];
	printf("frames %d screen %04x\n", i, screen);
	for (y = 0; y < 24; y++) {
		for (x = 0; x < 40; x++) {
			int c = memory[screen + 40 * y + x] & 127;
			c = c < 64 ? c + 32 : c < 96 ? c - 64 : c;
			putchar(c >= 32 && c < 127 ? c : '.');
		}
		putchar('\n');
	}
	return 0;
}
