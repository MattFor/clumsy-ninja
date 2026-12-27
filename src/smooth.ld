/* The code goes into free space of the library, and its variables behind the end of the .bss section. */
MoveObject = 0xECC89C;
FindDepth = 0xECA9D8;
GetColour = 0xECFED8;
SetColour = 0xED0C98;
Release = 0xF5EAF0;
InteractiveMatrix = 0xED6C48;
AdvanceFrameRest = 0xF108EC;
CaptureRest = 0xF0FB50;
DestroyRest = 0xF0C9C4;
SECTIONS
{
	.text 0x946210 : { *(.text*) *(.rodata*) }
	.bss 0x21AC180 : { *(.bss*) *(COMMON) }
	/DISCARD/ : { *(.comment) *(.note*) }
}
