#ifndef LFT_TASKMAN_H
#define LFT_TASKMAN_H
long LFT_TS_Period( void );    /* timer period in 1.19 MHz PIT clocks */
void LFT_TS_Interrupt( void ); /* run one timer interrupt */
#endif
