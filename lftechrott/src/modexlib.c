/*
Copyright (C) 1994-1995 Apogee Software, Ltd.
Copyright (C) 2002-2015 icculus.org, GNU/Linux port
Copyright (C) 2017-2018 Steven LeVesque
Copyright (C) 2025-2026 lunarmeadow (she/her)
Copyright (C) 2025-2026 erysdren (it/its)

This program is free software; you can redistribute it and/or
modify it under the terms of the GNU General Public License
as published by the Free Software Foundation; either version 2
of the License, or (at your option) any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.

You should have received a copy of the GNU General Public License
along with this program.  If not, see <https://www.gnu.org/licenses/>.
*/

#include <SDL_render.h>
#include <SDL_stdinc.h>
#include <SDL_video.h>
#include <stdarg.h>
#include <fcntl.h>
#include <errno.h>
#include <string.h>
#include <stdio.h>
#include <ctype.h>
#include <stdlib.h>
#include <sys/stat.h>
#include <time.h>
#include "modexlib.h"
#include "isr.h"
#include "rt_actor.h"
#include "rt_cfg.h"
#include "rt_def.h"
#include "rt_draw.h"
#include "rt_playr.h"
#include "rt_util.h"
#include "rt_net.h" // for GamePaused
#include "rt_view.h"
#include "rt_vid.h"
#include "queue.h"
#include "lumpy.h"
#include "exeicon.c"

static void StretchMemPicture();
// GLOBAL VARIABLES

bool StretchScreen = 0; // bn�++
extern bool iG_aimCross;
extern bool sdl_fullscreen;
extern bool borderWindow;
extern bool borderlessWindow;
extern exit_t playstate;
extern int iG_X_center;
extern int iG_Y_center;
byte* iG_buf_center;

SDL_Surface* sdl_surface = NULL;

SDL_Window* window = NULL;

static SDL_Renderer* renderer = NULL;

SDL_Surface* unstretch_sdl_surface = NULL;

static SDL_Texture* sdl_texture = NULL;

SDL_Surface* temp = NULL;

// Queue *sdl_draw_obj_queue = NULL;

bool doRescaling = false;

int linewidth;
// int    ylookup[MAXSCREENHEIGHT];
int ylookup[MAXSCREENHEIGHT]; // just set to max res
byte* page1start;
byte* page2start;
byte* page3start;
int screensize;
byte* bufferofs;
byte* displayofs;
bool graphicsmode = false;
byte* bufofsTopLimit;
byte* bufofsBottomLimit;

void DrawCenterAim(void);

/*
====================
=
= GraphicsMode
=
====================
*/

// thank you - https://blog.gibson.sh/2015/04/13/how-to-integrate-your-sdl2-window-icon-or-any-image-into-your-executable/
static void GetIconMasks(Uint32* r, Uint32* g, Uint32* b, Uint32* a)
{
	#if SDL_BYTEORDER == SDL_BIG_ENDIAN
		*shift = (my_icon.bytes_per_pixel == 3) ? 8 : 0;
		*r = 0xff000000 >> shift;
		*g = 0x00ff0000 >> shift;
		*b = 0x0000ff00 >> shift;
		*a = 0x000000ff >> shift;
	#else
		*r = 0x000000ff;
		*g = 0x0000ff00;
		*b = 0x00ff0000;
		*a = (barrett_icon.bytes_per_pixel == 3) ? 0 : 0xff000000;
	#endif
}

void FreeFramebuffer(void)
{
	if(sdl_texture != NULL)
	{
		SDL_DestroyTexture(sdl_texture);
		sdl_texture = NULL;
	}

	if(sdl_surface != NULL)
	{
		SDL_FreeSurface(sdl_surface);
		sdl_surface = NULL;
	}

	if(unstretch_sdl_surface != NULL)
	{
		SDL_FreeSurface(unstretch_sdl_surface);
		unstretch_sdl_surface = NULL;
	}
}
void AllocateFramebuffer(void)
{
	sdl_texture = SDL_CreateTexture(renderer, SDL_PIXELFORMAT_ABGR8888,
									SDL_TEXTUREACCESS_STREAMING,
								 FRAMEBUFFERWIDTH, FRAMEBUFFERHEIGHT);

	sdl_surface = SDL_CreateRGBSurface(0, FRAMEBUFFERWIDTH,
									   FRAMEBUFFERHEIGHT, 8, 0, 0, 0, 0);

	if (unstretch_sdl_surface == NULL)
	{
		/* should really be just 320x200, but there is code all over the
		 *   places which crashes then */
		unstretch_sdl_surface =
		SDL_CreateRGBSurface(SDL_SWSURFACE, FRAMEBUFFERWIDTH,
							 FRAMEBUFFERHEIGHT, 8, 0, 0, 0, 0);
	}

	SDL_SetSurfaceRLE(sdl_surface, 1);
}

// LFTech: windowed mode. The window gets a normal title bar and a 4:3
// size that fits on the screen with room to drag it around.
void FitWindowToScreen(void)
{
	SDL_Rect scrBounds;
	int disp, w, h;

	if (window == NULL)
	{
		Error("Could not find window to resize.\n");
		exit(1);
	}

	if (sdl_fullscreen)
		return;

	disp = SDL_GetWindowDisplayIndex(window);
	if (disp < 0)
		disp = 0;
	SDL_GetDisplayUsableBounds(disp, &scrBounds);

	// 80% of the usable height (taskbar excluded), same shape as the game's
	// picture (so no black bars), never wider than 90% of the screen
	h = scrBounds.h * 4 / 5;
	w = (int)((long long)h * VIRTUALWIDTH / VIRTUALHEIGHT);
	if (w > scrBounds.w * 9 / 10)
	{
		w = scrBounds.w * 9 / 10;
		h = (int)((long long)w * VIRTUALHEIGHT / VIRTUALWIDTH);
	}
	if (w < 320) w = 320;
	if (h < 240) h = 240;

	SDL_SetWindowSize(window, w, h);
	SDL_SetWindowPosition(window, SDL_WINDOWPOS_CENTERED_DISPLAY(disp),
						  SDL_WINDOWPOS_CENTERED_DISPLAY(disp));
}

// LFTech: mode 0 = fullscreen, 1 = window with title bar, 2 = borderless window
void LFT_SetDisplayMode(int mode)
{
	if (window == NULL)
		return;

	if (mode == 0)
	{
		SDL_SetWindowFullscreen(window, SDL_WINDOW_FULLSCREEN_DESKTOP);
		sdl_fullscreen = 1;
		borderWindow = 0;
		borderlessWindow = 0;
	}
	else
	{
		SDL_SetWindowFullscreen(window, 0);
		SDL_SetWindowBordered(window, mode == 1 ? SDL_TRUE : SDL_FALSE);
		sdl_fullscreen = 0;
		borderWindow = (mode == 1);
		borderlessWindow = (mode == 2);
		FitWindowToScreen();
	}
	LFT_UpdateMouseCapture();
}

// LFTech: mouse capture in a window works like 86Box. Click in the window
// to grab the mouse; Ctrl+End (or Ctrl+G) lets it go so you can drag the
// title bar. It is also let go when you open the menu, pause, or switch
// away, and grabbed again when play resumes.
bool lft_mouse_grab = 1;
static int lft_captured = -1;
static int lft_wasplaying = -1;

// LFTech: when the window last got the keyboard back
static Uint32 lft_focus_time;
Uint32 LFT_FocusTime(void)
{
	return lft_focus_time;
}

// LFTech: the game only gets the mouse while it is captured (86Box style)
int LFT_MouseCaptured(void)
{
	return lft_captured == 1;
}

void LFT_ReleaseMouse(void)
{
	lft_mouse_grab = 0;
	LFT_UpdateMouseCapture();
}

// returns 1 if the click was used to grab the mouse (and should be ignored)
int LFT_ClickInWindow(void)
{
	if (lft_captured == 1 || !mouseenabled)
		return 0;
	lft_mouse_grab = 1;
	LFT_UpdateMouseCapture();
	return 1;
}

void LFT_ToggleMouseRelease(void)
{
	if (lft_captured == 1)
		LFT_ReleaseMouse();
	else
		LFT_ClickInWindow();
}

void LFT_UpdateMouseCapture(void)
{
	extern bool inmenu;
	int want, focused, playing;

	if (window == NULL)
		return;

	focused = ((SDL_GetWindowFlags(window) & SDL_WINDOW_INPUT_FOCUS) != 0) &&
			  !(SDL_GetWindowFlags(window) & SDL_WINDOW_MINIMIZED);
	playing = !inmenu && !GamePaused && (playstate == ex_stillplaying);

	if (playing != lft_wasplaying)
	{
		lft_wasplaying = playing;
		lft_mouse_grab = playing; // grab when play starts, let go in menus
	}
	if (!focused)
		lft_mouse_grab = 0;

	if (sdl_fullscreen)
		want = mouseenabled && focused;
	else
		want = mouseenabled && focused && lft_mouse_grab;

	if (want == lft_captured)
		return;
	lft_captured = want;

	// title bar hint, like 86Box
	if (sdl_fullscreen || !mouseenabled)
		SDL_SetWindowTitle(window, "LFTech ROTT");
	else if (want)
		SDL_SetWindowTitle(window, "LFTech ROTT - Press Ctrl+End to release mouse");
	else
		SDL_SetWindowTitle(window, "LFTech ROTT - Click to capture mouse");

	SDL_SetRelativeMouseMode(want ? SDL_TRUE : SDL_FALSE);
	SDL_SetWindowMouseGrab(window, want ? SDL_TRUE : SDL_FALSE);
	if (want)
		SDL_GetRelativeMouseState(NULL, NULL); // drop movement made while free
}

void GraphicsMode(void)
{
	Uint32 flags = 0;

	// SDL_SetRelativeMouseMode(SDL_TRUE);

	if (sdl_fullscreen)
		flags = SDL_WINDOW_FULLSCREEN_DESKTOP;
	else if (borderlessWindow)
		flags = SDL_WINDOW_BORDERLESS;
	else
		borderWindow = 1;

	window = SDL_CreateWindow("LFTech ROTT", SDL_WINDOWPOS_CENTERED,
							  SDL_WINDOWPOS_CENTERED, VIRTUALWIDTH,
							  VIRTUALHEIGHT, flags | SDL_WINDOW_RESIZABLE);

	if (window == NULL)
	{
		Error("Could not set video mode\n");
		exit(1);
	}

	FitWindowToScreen();

	renderer = SDL_CreateRenderer(window, -1, SDL_RENDERER_ACCELERATED);

	Uint32 r,g,b,a = 0;

	GetIconMasks(&r, &g, &b, &a);

	SDL_Surface* icon = SDL_CreateRGBSurfaceFrom((void*)barrett_icon.pixel_data,
		barrett_icon.width, barrett_icon.height, barrett_icon.bytes_per_pixel*8,
		barrett_icon.bytes_per_pixel*barrett_icon.width, r, g, b, a);

	SDL_SetWindowIcon(window, icon);
	
	SDL_FreeSurface(icon);
}

/*
====================
=
= SetTextMode
=
====================
*/
void SetTextMode(void)
{
	if (SDL_WasInit(SDL_INIT_VIDEO) == SDL_INIT_VIDEO)
	{
		if (sdl_surface != NULL)
		{
			SDL_FreeSurface(sdl_surface);

			sdl_surface = NULL;
		}

		SDL_QuitSubSystem(SDL_INIT_VIDEO);
	}
}

/*
====================
=
= WaitVBL
=
====================
*/

// duplicate in-game frame sync method
void WaitVBL(void)
{
	int tc, oldtime;

	tc = oldtime = GetTicCount();
	while (tc == oldtime)
	{
		tc = GetTicCount();
	}
}

/*
=======================
=
= VL_SetVGAPlaneMode
=
=======================
*/

void VL_SetVGAPlaneMode(void)
{
	int i, offset;

	//
	// set up lookup tables
	//
	// bna--   linewidth = 320;
	linewidth = FRAMEBUFFERWIDTH;

	offset = 0;

	for (i = 0; i < FRAMEBUFFERHEIGHT; i++)
	{
		ylookup[i] = offset;
		offset += linewidth;
	}

	//    screensize=MAXSCREENHEIGHT*MAXSCREENWIDTH;
	screensize = FRAMEBUFFERHEIGHT * FRAMEBUFFERWIDTH;

	page1start = sdl_surface->pixels;
	page2start = sdl_surface->pixels;
	page3start = sdl_surface->pixels;
	displayofs = page1start;
	bufferofs = page2start;

	iG_X_center = FRAMEBUFFERWIDTH / 2;
	iG_Y_center = (FRAMEBUFFERHEIGHT / 2); //+10 = move aim down a bit

	iG_buf_center =
		(byte*)(bufferofs +
				(screensize /
				 2)); //(iG_Y_center*FRAMEBUFFERWIDTH);//+iG_X_center;

	bufofsTopLimit = (byte*)(bufferofs + screensize - FRAMEBUFFERWIDTH);
	bufofsBottomLimit = (byte*)(bufferofs + FRAMEBUFFERWIDTH);

	// start stretched
	EnableScreenStretch();
	VH_UpdateScreen();
}

/*
=======================
=
= VL_CopyPlanarPage
=
=======================
*/
void VL_CopyPlanarPage(byte* src, byte* dest)
{
	memcpy(dest, src, screensize);
}

/*
=================
=
= VL_ClearBuffer
=
= Fill the entire video buffer with a given color
=
=================
*/

void VL_ClearBuffer(byte* buf, byte color)
{
	memset((byte*)buf, color, screensize);
}

/*
=================
=
= VL_ClearVideo
=
= Fill the entire video buffer with a given color
=
=================
*/

void VL_ClearVideo(byte color)
{
	memset(sdl_surface->pixels, color,
		   FRAMEBUFFERWIDTH * FRAMEBUFFERHEIGHT);
}

void RescaleAreaOfTexture(SDL_Renderer* render, SDL_Texture* source,
						  SDL_Rect src, SDL_Rect dest)
{
	SDL_Texture* sourceToResize =
		SDL_CreateTexture(render, SDL_PIXELFORMAT_RGBA8888,
						  SDL_TEXTUREACCESS_TARGET, src.w, src.h);
	SDL_SetRenderTarget(render, sourceToResize);
	SDL_RenderCopy(render, source, &src, NULL);
	// the folowing line should reset the target to default(the screen)
	SDL_SetRenderTarget(render, NULL);

	SDL_RenderCopy(render, sourceToResize, NULL, &dest);
	SDL_DestroyTexture(sourceToResize);
}

int hudRescaleFactor = 1;

void RenderSurface(void)
{
	if(sdl_surface == NULL)
		return;

	SDL_Texture* newTex = SDL_CreateTextureFromSurface(renderer, sdl_surface);

	if (newTex == NULL)
	{
		Error("CreateTextureFromSurface failed: %s\n", SDL_GetError());
		exit(1);
	}

	SDL_RenderClear(renderer);

	SDL_RenderCopy(renderer, newTex, NULL, NULL);

	if (!StretchScreen && hudRescaleFactor > 1 && doRescaling)
	{
		if (SHOW_TOP_STATUS_BAR())
			RescaleAreaOfTexture(
				renderer, newTex,
				(SDL_Rect){(FRAMEBUFFERWIDTH - 320) >> 1,
							0,
							320,
							16},
				(SDL_Rect){(VIRTUALWIDTH - (320 * hudRescaleFactor)) >> 1,
						    0,
							320 * hudRescaleFactor,
						    16 * hudRescaleFactor}); // Status Bar
		if (SHOW_BOTTOM_STATUS_BAR())
			RescaleAreaOfTexture(
				renderer, newTex,
				(SDL_Rect){(FRAMEBUFFERWIDTH - 320) >> 1,
						    FRAMEBUFFERHEIGHT - 16,
							320,
							16},
				(SDL_Rect){(VIRTUALWIDTH - (320 * hudRescaleFactor)) >> 1,
						    VIRTUALHEIGHT - (16 * hudRescaleFactor),
							320 * hudRescaleFactor,
						    16 * hudRescaleFactor}); // Bottom Bar
	}

	SDL_RenderPresent(renderer);

	SDL_DestroyTexture(newTex);
}

/* C version of rt_vh_a.asm */

void VH_UpdateScreen(void)
{

	if (StretchScreen)
	{ // bna++
		StretchMemPicture();
	}
	else
	{
		DrawCenterAim();
	}

	RenderSurface();
}

void EnableScreenStretch(void)
{
	if (FRAMEBUFFERWIDTH <= 320 || StretchScreen)
		return;

	displayofs = (byte *)unstretch_sdl_surface->pixels +
					(displayofs - (byte*)sdl_surface->pixels);
	bufferofs = unstretch_sdl_surface->pixels;
	page1start = unstretch_sdl_surface->pixels;
	page2start = unstretch_sdl_surface->pixels;
	page3start = unstretch_sdl_surface->pixels;
	StretchScreen = 1;
}

void DisableScreenStretch(void)
{
	if (FRAMEBUFFERWIDTH <= 320 || !StretchScreen)
		return;

	displayofs = (byte*)sdl_surface->pixels +
				 (displayofs - (byte*)unstretch_sdl_surface->pixels);
	bufferofs = sdl_surface->pixels;
	page1start = sdl_surface->pixels;
	page2start = sdl_surface->pixels;
	page3start = sdl_surface->pixels;
	StretchScreen = 0;
	SDL_RenderSetLogicalSize(renderer, VIRTUALWIDTH,
							 VIRTUALHEIGHT);
	// SDL_RenderSetLogicalSize(renderer, 320, 200);
}

void EnableHudStretch(void)
{
	doRescaling = 1;
}

void DisableHudStretch(void)
{
	doRescaling = 0;
}

// bna section -------------------------------------------
static void StretchMemPicture()
{
	SDL_Rect src;
	SDL_Rect dest;

	src.x = 0;
	src.y = 0;
	src.w = 320;
	src.h = 200;

	dest.x = 0;
	dest.y = 0;
	dest.w = FRAMEBUFFERWIDTH;
	dest.h = FRAMEBUFFERHEIGHT;
	SDL_SoftStretch(unstretch_sdl_surface, &src, sdl_surface, &dest);
	SDL_RenderSetLogicalSize(renderer, 320,
							 240); // help keep aspect ratio of menus so that
								   // the game doesn't look stretched
}

// bna function added start
extern bool ingame;
extern exit_t playstate;
int iG_playerTilt;

extern int xhair_colour;
extern int xhair_gap;
extern int xhair_length;
extern int xhair_thickness;
extern bool xhair_prongs;
extern bool xhair_tshape;
extern bool xhair_dot;
extern bool xhair_spread;
extern bool xhair_usehp;
extern bool xhair_outline;

extern int shootcone;

int maxcone = 0;

void DrawCenterAim(void)
{
	// avoid continually realoading globals, keep everything local

	// drawing variables
	bool drawDot = xhair_dot, drawProngs = xhair_prongs, drawTShape = xhair_tshape;
	bool outline = xhair_outline;

	bool usePercentHealth = xhair_usehp;
	bool dynamicSpread = xhair_spread;

	int colour = egacolor[xhair_colour], outlinecolour = egacolor[BLACK], tempc;

	int gap = xhair_gap, length = xhair_length, thickness = xhair_thickness;

	int start = 0;
	
	// increase locality of globals, such as placing in register or nearby memory
	const int xcenter = iG_X_center;
	const int ycenter = iG_Y_center;
	const int screenW = FRAMEBUFFERWIDTH;
	const byte* backbufferTop = bufofsTopLimit;
	const byte* backbufferBottom = bufofsBottomLimit;
	const playertype* ply = locplayerstate;

	// dynamic health
	int percenthealth = (locplayerstate->health * 10) /
						MaxHitpointsForCharacter(locplayerstate);

	int hpcolour = percenthealth < 3	? egacolor[RED]
				 : percenthealth < 4 	? egacolor[YELLOW]
										: egacolor[GREEN];


	if(thickness > 1)
	{
		// find left edge of thickness (for instance, 3 means -1 to 1 in terms of line offsets)
		start = round(0 - (float)thickness / 2);

		// compensate for thickness on center dot/small gaps
		gap += thickness;
	}

	if(thickness == 1)
	{
		start = 0;
	}

	if (iG_aimCross && !GamePaused && 
		playstate != ex_died && ingame == true &&
		screenW > 320)
	{
		if(usePercentHealth)
			colour = hpcolour;

		// get center of back buffer as char pointer
		iG_buf_center = (byte*)(bufferofs + ((ycenter) * screenW));

		if(dynamicSpread)
		{
			// only show spread for bullet weapons ready to fire while attacking
			if(ply->buttonheld[bt_attack] && ply->weapon <= wp_mp40 &&
			  !ply->weapondowntics && !ply->weaponuptics)
			{
				// find widest part of spread pattern over trigger pull
				// x + y shoot offset
				maxcone = max(maxcone, abs(shootcone));
				gap = maxcone + thickness;
			}
			else if(locplayerstate->weapon > wp_mp40)
			{
				// show regular gap for missile and magic weapons
				gap = xhair_gap;

				// reset maxcone for next burst
				maxcone = 0;
			}
			else
			{
				// if using bullet weapon, reset to zero gap
				gap = thickness;

				maxcone = 0;
			}
		}

		// draw center dot
		if(drawDot)
		{
			// draw pixels along center with x/y thickness offsets
			for(int x = start; x < thickness; x++)
			for(int y = start; y < thickness; y++)
			{
				int ycoord = y != 0 ? screenW * y : 0;

				tempc = colour;

				// calculate edges
				if(outline && thickness > 2 && (y == start || y == thickness - 1 || x == start || x == thickness - 1))
					colour = outlinecolour;

				*(iG_buf_center + xcenter + x + ycoord) = colour;

				// swap colour back for non-edge pixels
				colour = tempc;
			}
		}

		if(drawProngs)
		{
			// left line
			for (int x = xcenter - (gap + length); x <= xcenter - gap; x++)
			{
				// loop and draw lines vertically offset along thickness
				for(int yc = start; yc < thickness; yc++)
				{
					// add nothing when current y thickness is zero, to avoid shifting down by screenwidth.
					int ycoord = yc != 0 ? screenW * yc : 0;

					tempc = colour;

					// calculate edges
					if(outline && thickness > 2 && (yc == start || yc == thickness - 1 || x == xcenter - (gap + length) || x == xcenter - gap))
						colour = outlinecolour;

					// calculate screen position
					if ((iG_buf_center + x + ycoord < backbufferTop) &&
						(iG_buf_center + x + ycoord > backbufferBottom))
					{
						*(iG_buf_center + x + ycoord) = colour;
					}

					// swap colour back for non-edge pixels
					colour = tempc;
				}
			}
			
			// right line
			for (int x = xcenter + gap; x <= xcenter + (gap + length); x++)
			{
				// loop and draw lines vertically offset along thickness
				for(int yc = start; yc < thickness; yc++)
				{
					// add nothing when current y thickness is zero, to avoid shifting down by screenwidth.
					int ycoord = yc != 0 ? screenW * yc : 0;

					tempc = colour;

					// calculate edges
					if(outline && thickness > 2 && (yc == start || yc == thickness - 1 || x == xcenter + gap || x == xcenter + (gap + length)))
						colour = outlinecolour;

					// calculate screen position
					if ((iG_buf_center + x + ycoord < backbufferTop) &&
						(iG_buf_center + x + ycoord > backbufferBottom))
					{
						*(iG_buf_center + x + ycoord) = colour;
					}

					// swap colour back for non-edge pixels
					colour = tempc;
				}
			}
			
			// top line
			if(!drawTShape)
			{
				for (int x = (gap + length); x >= gap; x--)
				{
					// loop and draw lines horizontally offset along thickness
					for(int xc = start; xc < thickness; xc++)
					{
						// int xcoord = xc != 0 ? FRAMEBUFFERWIDTH * xc : 0;

						tempc = colour;

						// calculate edges
						if(outline && thickness > 2 && (xc == start || xc == thickness - 1 || x == gap + length || x == gap))
							colour = outlinecolour;

						// calculate screen position
						if (((iG_buf_center - (x * screenW) + xcenter + xc) <
								backbufferTop) &&
							((iG_buf_center - (x * screenW) + xcenter + xc) >
								backbufferBottom))
						{
							*(iG_buf_center - (x * screenW) + xcenter + xc) = colour;
						}

						// swap colour back for non-edge pixels
						colour = tempc;
					}
				}
			}

			// bottom line
			for (int x = gap; x <= (gap + length); x++)
			{
				// loop and draw lines horizontally offset along thickness
				for(int xc = start; xc < thickness; xc++)
				{
					// int xcoord = xc != 0 ? iG_X_center * xc : iG_X_center;

					tempc = colour;

					// calculate edges
					if(outline && thickness > 2 && (xc == start || xc == thickness - 1 || x == gap + length || x == gap))
						colour = outlinecolour;

					// calculate screen position
					if (((iG_buf_center + (x * screenW) + xcenter + xc) <
							backbufferTop) &&
						((iG_buf_center + (x * screenW) + xcenter + xc) >
							backbufferBottom))
					{
						*(iG_buf_center + (x * screenW) + xcenter + xc) = colour;
					}

					colour = tempc;
				}
			}
		}
	}
}

// bna function added end

// bna section -------------------------------------------

void sdl_handle_window_events(const SDL_Event* event)
{
	switch (event->window.event)
	{
		case SDL_WINDOWEVENT_FOCUS_LOST:
		case SDL_WINDOWEVENT_MINIMIZED:
			// LFTech: forget keys held when switching away, so nothing
			// stays pressed (their key-ups go to the other window)
			LFT_ClearKeyboard();
			LFT_UpdateMouseCapture();
			break;
		case SDL_WINDOWEVENT_FOCUS_GAINED:
			lft_focus_time = SDL_GetTicks();
			LFT_ClearKeyboard();
			LFT_UpdateMouseCapture();
			break;
		case SDL_WINDOWEVENT_RESTORED:
			LFT_UpdateMouseCapture();
			break;
		case SDL_WINDOWEVENT_CLOSE:
		{
			SDL_Event quit;
			quit.type = SDL_QUIT;
			SDL_PushEvent(&quit);
			break;
		}
	}
}

// extern int tics;

// void CalcTics (void);

// void DrawRotatedScreen(int cx, int cy, byte *destscreen, int angle, int
// scale, int masked)

void DoScreenRotateScale(int w, int h, SDL_Texture* tex, float angle,
						 float scrScale)
{

	SDL_RenderClear(renderer);

	SDL_Rect output;

	output.w = abs((int)((float)w * scrScale));

	output.h = abs((int)((float)h * scrScale));

	// if (output.w < MinScreenWidth)
	// output.w = MinScreenWidth;
	// if (output.h < MinScreenHeight)
	// output.h = MinScreenHeight;

	output.x = (FRAMEBUFFERWIDTH - output.w) >> 1;

	output.y = (FRAMEBUFFERHEIGHT - output.h) >> 1;

	SDL_RenderCopyEx(renderer, tex, NULL, &output, angle, NULL, SDL_FLIP_NONE);

	SDL_RenderPresent(renderer);
}

SDL_Texture* GetMainSurfaceAsTexture(void)
{
	return SDL_CreateTextureFromSurface(renderer, sdl_surface);
}

const SDL_Renderer* GetRenderer(void)
{
	return renderer;
}
