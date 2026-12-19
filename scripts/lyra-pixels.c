// SPDX-License-Identifier: MIT
/* RK3506 GPIO v2 PORT_DR_L. Upper half selects which output bits to update.
 * The Python caller holds exclusive Linux line handles while this runs.
 * Only SPI data and clock are touched here. CS, reset and D/C stay on gpiolib.
 */
#define MOSI (1u << 6)
#define CLK  (1u << 7)
#define MASK ((MOSI | CLK) << 16)

void send_pixels(volatile unsigned *port, const unsigned char *buf, unsigned len)
{
	for (unsigned i = 0; i < len; i++) {
		unsigned byte = buf[i];

		for (unsigned bit = 128; bit; bit >>= 1) {
			unsigned value = MASK | ((byte & bit) ? MOSI : 0);

			*port = value;
			*port = value | CLK;
		}
	}
	*port = MASK;
}
