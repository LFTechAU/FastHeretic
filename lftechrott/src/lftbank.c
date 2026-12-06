// LFTech ROTT: "Doom tuned for ROTT" FM bank.
// Starts from libADLMIDI's built-in Doom 1.9 bank (bank 14) and changes
// each instrument's loudness (carrier total level) and octave so the
// songs keep the balance they were written for on Apogee's ROTT bank
// (bank 67). Optionally takes the drums from ROTT's bank. The numbers in
// lftbank_tables.h were measured by tools/lftbank/calibrate.c.

#include <string.h>
#include <adlmidi.h>
#include "lftbank.h"
#include "lftbank_tables.h" /* doom tables */
#include "lftbank_raptor.h" /* raptor tables */

static void AdjustLevel(ADL_Instrument* ins, float db)
{
	int steps, v, k;
	int ops[4] = {0, 0, 0, 0};

	if (db == 0)
		return;
	steps = (int)(db >= 0 ? db / 0.75f + 0.5f : db / 0.75f - 0.5f);

	// operators[0] = carrier, [1] = modulator (second voice: [2], [3]).
	// In additive mode (connection bit set) the modulator is heard too.
	ops[0] = 1;
	if (ins->fb_conn1_C0 & 1)
		ops[1] = 1;
	if (ins->inst_flags & (ADLMIDI_Ins_4op | ADLMIDI_Ins_Pseudo4op))
	{
		ops[2] = 1;
		if (ins->fb_conn2_C0 & 1)
			ops[3] = 1;
	}

	for (k = 0; k < 4; k++)
	{
		if (!ops[k])
			continue;
		v = (ins->operators[k].ksl_l_40 & 0x3F) - steps; // TL: higher = quieter
		if (v < 0) v = 0;
		if (v > 63) v = 63;
		ins->operators[k].ksl_l_40 = (ins->operators[k].ksl_l_40 & 0xC0) | v;
	}
}

static void Apply(struct ADL_MIDIPlayer* p, int perc, const float* db,
				  const signed char* oct, int first, int last)
{
	ADL_BankId id;
	ADL_Bank bank;
	ADL_Instrument ins;
	int i;

	id.percussive = perc;
	id.msb = 0;
	id.lsb = 0;
	if (adl_getBank(p, &id, 0, &bank) < 0)
		return;
	for (i = first; i <= last; i++)
	{
		if (adl_getInstrument(p, &bank, i, &ins) < 0)
			continue;
		AdjustLevel(&ins, db[i]);
		if (oct && oct[i])
		{
			ins.note_offset1 += 12 * oct[i];
			ins.note_offset2 += 12 * oct[i];
		}
		adl_setInstrument(p, &bank, i, &ins);
	}
}

void LFT_LoadTunedBank(struct ADL_MIDIPlayer* p, int src, int rottdrums)
{
	static ADL_Instrument drums[128];
	ADL_BankId id;
	ADL_Bank bank;
	int i;

	if (rottdrums)
	{
		// copy ROTT's own drum kit first
		adl_setBank(p, LFT_BANK_ROTT);
		id.percussive = 1; id.msb = 0; id.lsb = 0;
		if (adl_getBank(p, &id, 0, &bank) >= 0)
			for (i = 0; i < 128; i++)
				adl_getInstrument(p, &bank, i, &drums[i]);
	}

	const float *meldb = lft_meldb, *drumdb = lft_drumdb, *rdrumdb = lft_rottdrumdb;
	const signed char* meloct = lft_meloct;
	if (src == LFT_BANK_RAPTOR)
	{
		meldb = rap_meldb; drumdb = rap_drumdb; rdrumdb = rap_rottdrumdb; meloct = rap_meloct;
	}
	else
		src = LFT_BANK_DOOM;

	adl_setBank(p, src);
	Apply(p, 0, meldb, meloct, 0, 127);

	if (rottdrums)
	{
		id.percussive = 1; id.msb = 0; id.lsb = 0;
		if (adl_getBank(p, &id, 0, &bank) >= 0)
			for (i = 0; i < 128; i++)
				adl_setInstrument(p, &bank, i, &drums[i]);
		Apply(p, 1, rdrumdb, NULL, 0, 127);
	}
	else
		Apply(p, 1, drumdb, NULL, 0, 127);
}
