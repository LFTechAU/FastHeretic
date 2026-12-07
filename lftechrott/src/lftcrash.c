// LFTech ROTT: on Windows, write what the game prints to lftrott-log.txt
// and, if it crashes, where it crashed to lftrott-crash.txt (both next to
// lftrott.exe), so a crash can be found from the unstripped exe.
#ifdef _WIN32
#include <windows.h>
#include <stdio.h>
#include <string.h>
#include <io.h>

static char lft_dir[MAX_PATH];

static void LFT_Path(char* out, const char* name)
{
	snprintf(out, MAX_PATH, "%s%s", lft_dir, name);
}

static LONG WINAPI LFT_CrashFilter(EXCEPTION_POINTERS* ep)
{
	char path[MAX_PATH];
	FILE* f;
	CONTEXT ctx = *ep->ContextRecord;
	DWORD64 base = (DWORD64)GetModuleHandleA(NULL);
	int i;

	LFT_Path(path, "lftrott-crash.txt");
	f = fopen(path, "w");
	if (f)
	{
		fprintf(f, "LFTech ROTT crash\nexception %08lX at %p\nexe base %p\n",
				ep->ExceptionRecord->ExceptionCode,
				ep->ExceptionRecord->ExceptionAddress, (void*)base);
		if (ep->ExceptionRecord->ExceptionCode == EXCEPTION_ACCESS_VIOLATION &&
			ep->ExceptionRecord->NumberParameters >= 2)
			fprintf(f, "%s address %p\n",
					ep->ExceptionRecord->ExceptionInformation[0] ? "writing" : "reading",
					(void*)ep->ExceptionRecord->ExceptionInformation[1]);
		fprintf(f, "stack (exe offsets; other modules shown in full):\n");
		for (i = 0; i < 48 && ctx.Rip; i++)
		{
			DWORD64 imagebase = 0;
			PRUNTIME_FUNCTION fn;
			HMODULE mod = NULL;
			char modname[MAX_PATH] = "?";

			GetModuleHandleExA(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS |
								   GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
							   (LPCSTR)ctx.Rip, &mod);
			if (mod)
				GetModuleFileNameA(mod, modname, sizeof(modname));
			if ((DWORD64)mod == base)
				fprintf(f, "  lftrott.exe+0x%llx\n", (unsigned long long)(ctx.Rip - base));
			else
				fprintf(f, "  %p %s\n", (void*)ctx.Rip, strrchr(modname, '\\') ? strrchr(modname, '\\') + 1 : modname);

			fn = RtlLookupFunctionEntry(ctx.Rip, &imagebase, NULL);
			if (fn)
			{
				PVOID handler;
				DWORD64 frame;
				RtlVirtualUnwind(UNW_FLAG_NHANDLER, imagebase, ctx.Rip, fn, &ctx,
								 &handler, &frame, NULL);
			}
			else
			{
				ctx.Rip = *(DWORD64*)ctx.Rsp;
				ctx.Rsp += 8;
			}
		}
		fclose(f);
	}
	fflush(stdout);
	fflush(stderr);
	return EXCEPTION_CONTINUE_SEARCH;
}

void LFT_CrashSetup(void)
{
	char path[MAX_PATH];
	char* slash;

	GetModuleFileNameA(NULL, lft_dir, sizeof(lft_dir));
	slash = strrchr(lft_dir, '\\');
	if (slash)
		slash[1] = 0;
	else
		lft_dir[0] = 0;

	LFT_Path(path, "lftrott-log.txt");
	if (freopen(path, "w", stdout))
	{
		setvbuf(stdout, NULL, _IONBF, 0);
		_dup2(_fileno(stdout), _fileno(stderr));
	}
	SetUnhandledExceptionFilter(LFT_CrashFilter);
}
#else
void LFT_CrashSetup(void) {}
#endif
