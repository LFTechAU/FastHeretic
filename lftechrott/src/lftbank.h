#ifndef LFTBANK_H
#define LFTBANK_H
struct ADL_MIDIPlayer;
#define LFT_BANK_DOOM 14 /* libADLMIDI: DMX (Bobby Prince v2) = Doom 1.9 */
#define LFT_BANK_ROTT 67 /* libADLMIDI: Apogee ROTT v1.3 */
void LFT_LoadTunedBank(struct ADL_MIDIPlayer* p, int rottdrums);
#endif
