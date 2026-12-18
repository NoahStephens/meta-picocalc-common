#pragma once

#ifndef _ASMLANGUAGE
#define __CM0_REV 0x0000U
#define __MPU_PRESENT 0U
#define __NVIC_PRIO_BITS 2U
#define __Vendor_SysTickConfig 0U

typedef enum {
	NonMaskableInt_IRQn = -14,
	HardFault_IRQn = -13,
	SVCall_IRQn = -5,
	PendSV_IRQn = -2,
	SysTick_IRQn = -1,
} IRQn_Type;

#include <core_cm0.h>
#endif
