// SPDX-License-Identifier: Apache-2.0
#pragma once

#include <zephyr/drivers/fuel_gauge.h>
#include <zephyr/drivers/gpio.h>
#include <zephyr/drivers/led.h>
#include <zephyr/drivers/regulator.h>
#include <zephyr/sys/atomic.h>

enum {
	REG_VERSION = 1, REG_KEYS = 4, REG_LCD = 5, REG_FIFO = 9,
	REG_KEYBOARD = 10, REG_BATTERY = 11, REG_OFF = 14,
};

static const struct led_dt_spec lcd = LED_DT_SPEC_GET(DT_NODELABEL(lcd_backlight));
static const struct led_dt_spec keys_light = LED_DT_SPEC_GET(DT_NODELABEL(kbd_backlight));
static const struct gpio_dt_spec indicator = GPIO_DT_SPEC_GET(DT_NODELABEL(power_led), gpios);
static const struct i2c_dt_spec pmic = I2C_DT_SPEC_GET(DT_NODELABEL(axp2101));
static const struct device *const gauge = DEVICE_DT_GET(DT_ALIAS(fuel_gauge0));
static atomic_t lcd_level = ATOMIC_INIT(160);
static atomic_t keys_level;
static atomic_t battery;
static atomic_t blanked;
static atomic_t off_delay;

static void power_off(struct k_work *work)
{
	/* AXP2101 COMMON_CONFIG, software power-off request. */
	int err = i2c_reg_update_byte_dt(&pmic, 0x10, BIT(0), BIT(0));

	if (err) {
		printk("PMIC shutdown failed: %d\n", err);
		atomic_clear(&off_delay);
	}
}

static K_WORK_DELAYABLE_DEFINE(shutdown_work, power_off);

/* I2C target callbacks run in interrupt context. Defer all peripheral IO. */
static void write_register(uint8_t addr, uint8_t value)
{
	switch (addr) {
	case REG_LCD:
		atomic_set(&lcd_level, value);
		atomic_clear(&blanked);
		break;
	case REG_KEYBOARD:
		atomic_set(&keys_level, value);
		break;
	case REG_OFF:
		/* Linux sends 1. Keep factory grace time for filesystem shutdown. */
		if (atomic_cas(&off_delay, 0, MAX(value, 6))) {
			k_work_schedule(&shutdown_work, K_SECONDS(MAX(value, 6)));
		}
		break;
	}
}

static void sample_battery(void)
{
	union fuel_gauge_prop_val val;
	uint8_t status;

	if (!device_is_ready(gauge) ||
	    fuel_gauge_get_prop(gauge, FUEL_GAUGE_PRESENT_STATE, &val)) {
		return;
	}
	if (!val.present_state) {
		atomic_clear(&battery);
		return;
	}
	if (fuel_gauge_get_prop(gauge, FUEL_GAUGE_RELATIVE_STATE_OF_CHARGE_PCT, &val) ||
	    val.relative_state_of_charge_pct > 100 ||
	    i2c_reg_read_byte_dt(&pmic, 0x01, &status)) {
		return;
	}
	/* AXP2101 STATUS2 bits 7:5 indicate battery current direction. */
	atomic_set(&battery, val.relative_state_of_charge_pct | ((status >> 5) == 1 ? 128 : 0));
}

static void update_light(const struct led_dt_spec *led, int value, int *prev)
{
	if (value != *prev && device_is_ready(led->dev) &&
	    !led_set_brightness_dt(led, DIV_ROUND_UP(value * 100, 255))) {
		*prev = value;
	}
}

static void service_loop(void)
{
	int last_lcd = -1, last_keys = -1;
	int64_t next_poll = 0;
	bool first = true;

	int last_indicator = -1;
	bool has_indicator = gpio_is_ready_dt(&indicator) &&
			     gpio_pin_configure_dt(&indicator, GPIO_OUTPUT_INACTIVE) == 0;

	while (true) {
		/* Keep D201 and both backlights in sync without cutting Lyra power. */
		bool awake = !atomic_get(&blanked);

		if (has_indicator && last_indicator != awake &&
		    gpio_pin_set_dt(&indicator, awake) == 0) {
			last_indicator = awake;
			printk("PicoCalc power LED %s\n", awake ? "on" : "off");
		}
		update_light(&lcd, awake ? atomic_get(&lcd_level) : 0, &last_lcd);
		update_light(&keys_light, awake ? atomic_get(&keys_level) : 0, &last_keys);
		if (k_uptime_get() >= next_poll) {
			sample_battery();
			if (first) {
				printk("PicoCalc PWM LCD=%d keys=%d gauge=%d battery=0x%x SD=%d\n",
				       last_lcd, last_keys, device_is_ready(gauge),
				       (unsigned int)atomic_get(&battery),
				       device_is_ready(DEVICE_DT_GET(DT_NODELABEL(sd_supply))) &&
				       regulator_is_enabled(DEVICE_DT_GET(DT_NODELABEL(sd_supply))));
				first = false;
			}
			next_poll = k_uptime_get() + 2000;
		}
		k_sleep(K_MSEC(25));
	}
}
