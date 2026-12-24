-- Boot fast, then hand the machine back at its real speed.
--
-- Running the whole session at 8x makes typing unusable: the //e repeats keys
-- in hardware, and at 8x a normal-length keypress crosses the repeat
-- threshold and sends the character several times.  The boot is the only part
-- worth hurrying, so speed is dropped back to 1x at the first console key wait.
--
--   BOOTSPEED    multiplier while booting
--   BOOTFRAMES   maximum frames to hold it for (60 = one emulated second)

local FAST   = tonumber(os.getenv("BOOTSPEED")  or "8")
local UNTIL  = tonumber(os.getenv("BOOTFRAMES") or "2000")

-- ReadLineWait is LDA $C000 / BPL ReadLineWait. Use the linked address
-- because rebuilding the kernel can move this loop. Standalone disk tests
-- with no console symbol still get the frame limit.
local prompt = tonumber(os.getenv("PROMPT_PC") or "", 16)
local frames = 0
local finished = false
local desktop = os.getenv("STUDIO_BOOT") == "1"
local desktop_start
manager.machine.video.throttle_rate = FAST

SUBSCRIPTION = emu.add_machine_frame_notifier(function()
    if finished then return end
    frames = frames + 1
    local pc = manager.machine.devices[":maincpu"].state["PC"].value
    local ready = prompt and (pc == prompt or pc == prompt + 3)
    if ready or frames >= UNTIL then
        if desktop and not desktop_start then
            desktop_start = frames
            manager.machine.natkeyboard:post("2 DRIVE DESK\n")
            return
        end
        -- RDText stays high until DESK enters graphics. Keep the floppy
        -- fast through that load but always return control on a bad disk.
        if desktop_start and frames - desktop_start < 4800 then
            local space = manager.machine.devices[":maincpu"].spaces["program"]
            if space:read_u8(0xc01a) >= 128 then return end
        end
        finished = true
        manager.machine.video.throttle_rate = 1.0
        print(string.format("[fastboot] %gx for %d frames, now real speed (%s)",
                            FAST, frames, ready and "prompt" or "limit"))
    end
end)
