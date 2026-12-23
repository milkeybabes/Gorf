-- Gorf Program 2, English DIP. Run in an empty capture directory.
-- Based on the TALK ring and idle loop from the supplied Gorf Speech Browser.
-- The ROM handles phonemes and inflection. Lua records one WAV per primitive.
local machine = manager.machine
local cpu = machine.devices[":maincpu"]
local mem = cpu.spaces.program
local keys = {
  0x115d,0x116d,0x1185,0x118c,0x11a8,0x11c7,0x11d7,0x11f6,
  0x1200,0x120a,0x122e,0x1237,0x1243,0x124b,0x1264,0x126b,
  0x1274,0x127b,0x1284,0x128d,0x1298,0x12b2,0x12ce,0x12db,
  0x12fc,0x1317,0xa985,0xa9a8,0xa9c1,0xb3be,0xb3d4,0xb3ef,
  0xb405,0xb426,0xb449,0xb465
}
local state, index, deadline = "boot", 1, 12
local function frame()
  local now = machine.time:as_double()
  cpu.spaces.io:read_u8(0x10) -- reset the 128-frame watchdog
  if state == "done" then return end
  if state == "playing" then
    if mem:read_u16(0xd125)==mem:read_u16(0xd127) and mem:read_u8(0xd124)==0 then
      -- The last phoneme is still on the chip. Leave a tail for it and STOP.
      state, deadline = "tail", now + 0.4
    elseif now > deadline then
      machine.sound:stop_recording()
      state="done"
      print("Speech timeout, check English Gorf Program 2 and SC-01")
      machine:exit()
    end
    return
  end
  if now < deadline then return end
  if state=="boot" then
    assert(emu.romname()=="gorf" and mem:read_u8(0x115d)==15 and mem:read_u8(0xa985)==34)
    if mem:read_u8(0xd124)~=0 or mem:read_u16(0xd125)~=mem:read_u16(0xd127) then return end
    -- EI / HALT / IN A,($10) / JP HALT keeps the resident interrupt service running.
    for i,v in ipairs({0xfb,0x76,0xdb,0x10,0xc3,1,0xd4}) do mem:write_u8(0xd3ff+i,v) end
    cpu.state["SP"].value=0xd7e0
    cpu.state["PC"].value=0xd400
    mem:write_u8(0xd0af,0)
    for _,port in ipairs({0x15,0x16,0x17,0x55,0x56,0x57}) do cpu.spaces.io:write_u8(port,0) end
    state,deadline="next",now+0.5
  elseif state=="tail" then
    machine.sound:stop_recording()
    index=index+1
    if index>#keys then
      state="done"
      print("All 36 speech WAVs closed")
      machine:exit()
    else
      state,deadline="next",now+0.1
    end
  else
    local name=string.format("voice_%04x.wav", keys[index])
    assert(machine.sound:start_recording(name), "Cannot open "..name)
    print(name,now)
    mem:write_u8(0xd111,0)
    mem:write_u16(0xd127,0xd112)
    mem:write_u16(0xd112,keys[index])
    mem:write_u16(0xd125,0xd114)
    state,deadline="playing",now+10
  end
end
if emu.add_machine_frame_notifier then
  gorf_capture_subscription=emu.add_machine_frame_notifier(frame)
else
  emu.register_frame_done(frame,"capture_speech")
end
