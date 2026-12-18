/* SPDX-License-Identifier: Apache-2.0 */

#include <zephyr/drivers/gpio.h>
#include <zephyr/drivers/regulator.h>
#include <zephyr/init.h>
#include <zephyr/kernel.h>

#define AUDIO DT_NODELABEL(audio_control)

BUILD_ASSERT(DT_ENUM_HAS_VALUE(DT_NODELABEL(pinctrl), swj_cfg, disable),
	     "PA14 is shared with SWCLK, disable SWJ before enabling auto-mute");

static const struct gpio_dt_spec amp = GPIO_DT_SPEC_GET(AUDIO, enable_gpios);
static const struct gpio_dt_spec jack = GPIO_DT_SPEC_GET(AUDIO, detect_gpios);
static struct gpio_callback jack_cb;

static void update_speakers(struct k_work *work)
{
	/* Stay muted on a read error. */
	gpio_pin_set_dt(&amp, gpio_pin_get_dt(&jack) == 0);
}

static K_WORK_DELAYABLE_DEFINE(jack_work, update_speakers);

static void jack_changed(const struct device *port, struct gpio_callback *cb, gpio_port_pins_t pins)
{
	gpio_pin_set_dt(&amp, 0);
	k_work_reschedule(&jack_work, K_MSEC(30));
}

static int audio_init(void)
{
	const struct device *buffer = DEVICE_DT_GET(DT_PHANDLE(AUDIO, audio_supply));
	const struct device *vsys = DEVICE_DT_GET(DT_PHANDLE(AUDIO, amp_supply));
	int ret;

	if (!gpio_is_ready_dt(&amp) || !gpio_is_ready_dt(&jack)) {
		return -ENODEV;
	}

	ret = gpio_pin_configure_dt(&amp, GPIO_OUTPUT_INACTIVE);
	if (ret < 0) {
		return ret;
	}

	if (!device_is_ready(buffer) || !device_is_ready(vsys) ||
	    !regulator_is_enabled(buffer) || !regulator_is_enabled(vsys)) {
		return -ENODEV;
	}

	ret = gpio_pin_configure_dt(&jack, GPIO_INPUT);
	if (ret < 0) {
		return ret;
	}

	gpio_init_callback(&jack_cb, jack_changed, BIT(jack.pin));
	ret = gpio_add_callback(jack.port, &jack_cb);
	if (ret < 0) {
		return ret;
	}

	ret = gpio_pin_interrupt_configure_dt(&jack, GPIO_INT_EDGE_BOTH);
	if (ret < 0) {
		gpio_remove_callback(jack.port, &jack_cb);
		return ret;
	}

	k_work_reschedule(&jack_work, K_MSEC(30));
	return 0;
}

SYS_INIT(audio_init, APPLICATION, CONFIG_APPLICATION_INIT_PRIORITY);
