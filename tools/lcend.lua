-- Exactly where the system's own dictionary ends in the language card, and
-- so how much room the system has left to grow into.  The last word the
-- boot source defines is the newest in the chain, so its EXIT is the end of
-- everything compiled into the card.  Sampling DP once a frame, which is
-- what this replaced, gave a figure that was wrong by hundreds of bytes in
-- either direction depending on what the last frame happened to compile.
--
--   LATESTV=$(printf '%d' 0x$(awk '/\.LATESTV$/{print $2}' build/forth.lbl)) \
--   WEXIT=$(printf '%d' 0x$(awk '/\.W_EXIT$/{print $2}' build/forth.lbl)) \
--   SDL_VIDEODRIVER=dummy mame apple2ee ... -autoboot_script tools/lcend.lua
local LATESTV, WEXIT = tonumber(os.getenv("LATESTV")), tonumber(os.getenv("WEXIT"))
local mem = manager.machine.devices[":maincpu"].spaces["program"]
local function w(a) return mem:read_u8(a) + 256 * mem:read_u8(a + 1) end
local frames = 0
SUBSCRIPTION = emu.add_machine_frame_notifier(function()
    frames = frames + 1
    if frames ~= 2400 then return end
    local hdr = w(LATESTV)
    local len = mem:read_u8(hdr + 4) & 0x3F
    local name = ""
    for i = 0, len - 1 do name = name .. string.char(mem:read_u8(hdr + 5 + i)) end
    local p = hdr + 5 + len + 3          -- past JSR DOCOL
    local guard = 0
    while w(p) ~= WEXIT and guard < 2000 do p = p + 2; guard = guard + 1 end
    print(string.format("LCEND latest=%s header=%04X end=%04X free=%d",
                        name, hdr, p + 2, 0xFFF9 - (p + 2)))
    manager.machine:exit()
end)
