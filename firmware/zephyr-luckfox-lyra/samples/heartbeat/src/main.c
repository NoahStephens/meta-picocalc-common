// SPDX-License-Identifier: Apache-2.0
#include <zephyr/kernel.h>
#include <zephyr/sys/barrier.h>

/* Local counter remains available to a debugger on the standalone Lyra. */
volatile uint32_t heartbeat;

#if DT_NODE_EXISTS(DT_NODELABEL(heartbeat_ram))
/* Shared ABI of the rk3506_rproc m0_status sysfs attribute. */
struct m0_status {
	uint32_t magic, version, seq, loops, micros_lo, micros_hi;
	uint32_t restart_cause, stage, isr_ticks, isr_max_cycles, vuart_resyncs;
};

static void publish(uint32_t count)
{
	volatile struct m0_status *s = (void *)DT_REG_ADDR(DT_NODELABEL(heartbeat_ram));
	uint64_t us = k_ticks_to_us_floor64(k_uptime_ticks());

	s->seq = count * 2U - 1U;
	barrier_dmem_fence_full();
	s->magic = 0x4d43484e;
	s->version = 1;
	s->loops = count;
	s->micros_lo = (uint32_t)us;
	s->micros_hi = us >> 32;
	s->restart_cause = 0;
	s->stage = 1;
	s->isr_ticks = 0;
	s->isr_max_cycles = 0;
	s->vuart_resyncs = 0;
	barrier_dmem_fence_full();
	s->seq = count * 2U;
}
#endif

int main(void)
{
	for (;;) {
		heartbeat++;
#if DT_NODE_EXISTS(DT_NODELABEL(heartbeat_ram))
		publish(heartbeat);
#endif
		k_sleep(K_SECONDS(1));
	}
}
