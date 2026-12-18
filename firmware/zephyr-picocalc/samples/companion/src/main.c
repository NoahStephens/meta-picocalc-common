// SPDX-License-Identifier: Apache-2.0
#include <zephyr/drivers/i2c.h>
#include <zephyr/input/input.h>
#include <zephyr/kernel.h>

#include "services.h"

#define KEY(k, v) [INPUT_KEY_##k] = v
static const uint8_t scans[] = {
	KEY(A, 'a'), KEY(B, 'b'), KEY(C, 'c'), KEY(D, 'd'),
	KEY(E, 'e'), KEY(F, 'f'), KEY(G, 'g'), KEY(H, 'h'),
	KEY(I, 'i'), KEY(J, 'j'), KEY(K, 'k'), KEY(L, 'l'),
	KEY(M, 'm'), KEY(N, 'n'), KEY(O, 'o'), KEY(P, 'p'),
	KEY(Q, 'q'), KEY(R, 'r'), KEY(S, 's'), KEY(T, 't'),
	KEY(U, 'u'), KEY(V, 'v'), KEY(W, 'w'), KEY(X, 'x'),
	KEY(Y, 'y'), KEY(Z, 'z'),
	KEY(0, '0'), KEY(1, '1'), KEY(2, '2'), KEY(3, '3'),
	KEY(4, '4'), KEY(5, '5'), KEY(6, '6'), KEY(7, '7'),
	KEY(8, '8'), KEY(9, '9'),
	KEY(F1, 0x81), KEY(F2, 0x82), KEY(F3, 0x83), KEY(F4, 0x84), KEY(F5, 0x85),
	KEY(LEFTALT, 0xa1), KEY(LEFTSHIFT, 0xa2), KEY(RIGHTSHIFT, 0xa3),
	KEY(RIGHTCTRL, 0xa5), KEY(LEFT, 0xb4), KEY(UP, 0xb5), KEY(DOWN, 0xb6),
	KEY(RIGHT, 0xb7), KEY(CAPSLOCK, 0xc1), KEY(DELETE, 0xd4), KEY(ESC, 0xb1),
	KEY(BACKSPACE, 8), KEY(ENTER, 10), KEY(TAB, 9), KEY(SPACE, ' '),
	KEY(APOSTROPHE, 39), KEY(BACKSLASH, 92), KEY(COMMA, ','), KEY(DOT, '.'),
	KEY(GRAVE, 96), KEY(KPPLUS, '+'), KEY(LEFTBRACE, '['), KEY(RIGHTBRACE, ']'),
	KEY(MINUS, '-'), KEY(SEMICOLON, ';'), KEY(SLASH, '/'),
};

struct key {
	uint8_t state;
	uint8_t scan;
};

K_MSGQ_DEFINE(keys, sizeof(struct key), 32, 1);

static void key_event(struct input_event *evt, void *user_data)
{
	if (evt->type != INPUT_EV_KEY) {
		return;
	}
	if (evt->code == INPUT_KEY_POWER && evt->value == 1) {
		atomic_xor(&blanked, 1);
		return;
	}
	if (evt->code >= ARRAY_SIZE(scans) || !scans[evt->code]) {
		return;
	}

	struct key key = {evt->value ? 1 : 3, scans[evt->code]};

	k_msgq_put(&keys, &key, K_NO_WAIT);
}

INPUT_CALLBACK_DEFINE(NULL, key_event, NULL);

/* Linux reads FIFO register 9 as an SMBus word, state first. */
static uint8_t reg;
static bool command;
static uint8_t next_byte;

static int begin_write(struct i2c_target_config *cfg)
{
	command = true;
	return 0;
}

static int receive(struct i2c_target_config *cfg, uint8_t byte)
{
	if (command) {
		reg = byte;
		command = false;
	} else if (reg & BIT(7)) {
		write_register(reg & 0x7f, byte);
		reg = 0;
	}
	return 0;
}

static int begin_read(struct i2c_target_config *cfg, uint8_t *byte)
{
	struct key key = {0};

	next_byte = 0;
	*byte = 0;
	if (reg == REG_FIFO) {
		k_msgq_get(&keys, &key, K_NO_WAIT);
		*byte = key.state;
		next_byte = key.scan;
	} else if (reg == REG_VERSION) {
		*byte = 1;
	} else if (reg == REG_KEYS) {
		*byte = MIN(31, k_msgq_num_used_get(&keys));
	} else {
		*byte = reg;
		switch (reg) {
		case REG_LCD: next_byte = atomic_get(&lcd_level); break;
		case REG_KEYBOARD: next_byte = atomic_get(&keys_level); break;
		case REG_BATTERY: next_byte = atomic_get(&battery); break;
		case REG_OFF: next_byte = atomic_get(&off_delay) != 0; break;
		default: *byte = 0; break;
		}
	}
	return 0;
}

static int more(struct i2c_target_config *cfg, uint8_t *byte)
{
	*byte = next_byte;
	next_byte = 0;
	return 0;
}

static int stop(struct i2c_target_config *cfg)
{
	return 0;
}

static const struct i2c_target_callbacks callbacks = {
	.write_requested = begin_write,
	.write_received = receive,
	.read_requested = begin_read,
	.read_processed = more,
	.stop = stop,
};

static struct i2c_target_config target = {.address = 0x1f, .callbacks = &callbacks};

int main(void)
{
	const struct device *bus = DEVICE_DT_GET(DT_NODELABEL(i2c1));
	int rc = device_is_ready(bus) ? i2c_target_register(bus, &target) : -ENODEV;

	printk("PicoCalc keyboard I2C target registration: %d\n", rc);
	service_loop();
	return rc;
}
