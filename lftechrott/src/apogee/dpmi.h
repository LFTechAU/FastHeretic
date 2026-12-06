/* LFTech ROTT: DOS memory locking is not needed outside DOS. */
#ifndef __DPMI_H
#define __DPMI_H
enum DPMI_Errors { DPMI_Warning = -2, DPMI_Error = -1, DPMI_Ok = 0 };
#define DPMI_LockMemory( a, l )           DPMI_Ok
#define DPMI_UnlockMemory( a, l )         DPMI_Ok
#define DPMI_LockMemoryRegion( s, e )     DPMI_Ok
#define DPMI_UnlockMemoryRegion( s, e )   DPMI_Ok
#define DPMI_Lock( variable )             DPMI_Ok
#define DPMI_Unlock( variable )           DPMI_Ok
#endif
