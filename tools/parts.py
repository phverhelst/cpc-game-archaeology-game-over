"""Where each part keeps its graphics and rooms, while it plays. Found from the code: the room routine
(LD A,(room) : LD C,3 : CALL multiply), and the block lookup `LD BC,table : ADD HL,BC : LD A,(HL) : INC HL :
LD H,(HL) : LD L,A : LD BC,reloc : ADD HL,BC` (see analysis/GRAPHICS.md)."""

PARTS = {
    1: dict(block_table=0x8730, block_reloc=0x3450, sprites=(0x4F5E, 0x6E4C),
            room_table=0x82B8, room_reloc=0x2C4E, room_var=0x7294, draw_room=0x27FF, boxes=0x8064,
            mirror_from=0x60, end_box=None),
    2: dict(block_table=0x8730, block_reloc=0x4732, sprites=(0x58DE, 0x6D70),
            room_table=0x8278, room_reloc=0x3EEE, room_var=0x6D80, draw_room=0x28EF, boxes=0x89D6,
            mirror_from=0x4C, end_box=(1, 0x68, 0xF8, 8, 8)),
}

# mirror_from: block offsets from this value up are drawn mirrored (twice the number of blocks: 48 in part I,
# 38 in part II). end_box: a collision box part II adds after every room's own boxes (&2970): type 1 at
# line &68 (104), byte &F8 (-8), 8 lines by 8 bytes, a strip of floor just left of the play area.
