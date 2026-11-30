; Lytelfort engine: the pixel loops (NASM, 32-bit flat, OpenWatcom register calls)
;
; lf_drawcol_  draws one wall column. Textures are 128 texels tall, so the
;   row is simply the top 7 bits of a 7.25 fixed-point v (no mask needed).
;   The colour map is 256-byte aligned: bl = texel makes ebx point at its shade.
; lf_drawspan_ draws one floor/ceiling row of a 64x64 flat. u (high 16 bits)
;   and v (low 16 bits) are packed 6.10 fixed point in one register.

        bits 32
        section _TEXT class=CODE use32
        section _DATA class=DATA use32
        group DGROUP _DATA

        section _DATA
        global _dc_dst, _dc_src, _dc_cmap, _dc_v, _dc_step, _dc_count
        global _ds_dst, _ds_src, _ds_cmap, _ds_pos, _ds_step, _ds_count
_dc_dst   dd 0
_dc_src   dd 0
_dc_cmap  dd 0
_dc_v     dd 0
_dc_step  dd 0
_dc_count dd 0
_ds_dst   dd 0
_ds_src   dd 0
_ds_cmap  dd 0
_ds_pos   dd 0
_ds_step  dd 0
_ds_count dd 0
spanend   dd 0

        section _TEXT
        global lf_drawcol_, lf_drawspan_

lf_drawcol_:
        push    ebp
        mov     ecx, [_dc_count]
        test    ecx, ecx
        jle     .done
        mov     edi, [_dc_dst]
        mov     esi, [_dc_src]
        mov     ebx, [_dc_cmap]
        mov     eax, [_dc_v]
        mov     ebp, [_dc_step]
        test    ecx, 1
        jz      .pairs
        mov     edx, eax                ; odd count: one pixel first
        shr     edx, 25
        add     eax, ebp
        mov     bl, [esi + edx]
        mov     bl, [ebx]
        mov     [edi], bl
        add     edi, 320
        dec     ecx
        jz      .done
.pairs:
        shr     ecx, 1
.loop:                                  ; two pixels a turn
        mov     edx, eax
        shr     edx, 25
        add     eax, ebp
        mov     bl, [esi + edx]
        mov     edx, eax
        shr     edx, 25
        add     eax, ebp
        mov     bl, [ebx]
        mov     [edi], bl
        mov     bl, [esi + edx]
        mov     bl, [ebx]
        mov     [edi + 320], bl
        add     edi, 640
        dec     ecx
        jnz     .loop
.done:
        pop     ebp
        ret

lf_drawspan_:
        push    ebp
        mov     ecx, [_ds_count]
        test    ecx, ecx
        jle     .done
        mov     edi, [_ds_dst]
        add     ecx, edi
        mov     [spanend], ecx
        mov     esi, [_ds_src]
        mov     ebx, [_ds_cmap]
        mov     eax, [_ds_pos]
        mov     ebp, [_ds_step]
.loop:
        mov     edx, eax
        mov     ecx, eax
        shr     edx, 26                 ; u: column 0..63
        shr     ecx, 4
        and     ecx, 0xfc0              ; v: row * 64
        add     eax, ebp
        or      edx, ecx
        mov     bl, [esi + edx]
        mov     bl, [ebx]
        mov     [edi], bl
        inc     edi
        cmp     edi, [spanend]
        jne     .loop
.done:
        pop     ebp
        ret
