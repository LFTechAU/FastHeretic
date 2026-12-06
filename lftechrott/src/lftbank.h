#ifndef LFTBANK_H
#define LFTBANK_H
struct ADL_MIDIPlayer;
#define LFT_BANK_DOOM 14 /* libADLMIDI: DMX (Bobby Prince v2) = Doom 1.9 */
#define LFT_BANK_ROTT 67 /* libADLMIDI: Apogee ROTT v1.3 */
#define LFT_BANK_RAPTOR 64 /* libADLMIDI: DMX (Scott Host) = Raptor */
#define LFT_GAIN_RAPTOR 0.6f /* output makeup, measured to match Doom tuned */
#define LFT_GAIN_RAPTOR_TUNED 0.6f
void LFT_LoadTunedBank(struct ADL_MIDIPlayer* p, int src, int rottdrums);
#endif
