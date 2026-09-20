-- One line per frame: the frame number and the program counter, so a boot
-- can be read as a timeline rather than a histogram.  profile.lua says
-- where the time went in total; this says when -- which is how the boot
-- turned out to be waiting on the disk between sectors, not compiling.
-- Map the addresses with build/forth.lbl; the phase split used in the
-- README is loader (below $0C00, or the controller PROM), disk (any D2
-- routine, or the monitor's WAIT), ReadLine (idle at the prompt), and
-- everything else compiling.
--
--   SDL_VIDEODRIVER=dummy mame apple2ee ... -autoboot_script tools/timeline.lua \
--       | grep '^T ' > build/timeline.txt
local frames = 0
SUBSCRIPTION = emu.add_machine_frame_notifier(function()
    frames = frames + 1
    local pc = manager.machine.devices[":maincpu"].state["PC"].value
    print(string.format("T %d %04X", frames, pc))
end)
