--[[
GlassSkin clock screensaver.

Jivelite's Clock applet knows its skins by name (Joggler, HD, WQVGA, ...); for any other skin
its styles are empty and the clock renders broken. The Clock screensaver is the default one
while the player is stopped, so GlassSkin brings its own: large time, localised date, alarm
bell, on the blurred cover of the last played album (or the skin wallpaper).

Hook: ScreenSavers opens a clock via appletManager:loadApplet("Clock") + one of its open*
methods, which all end in ClockApplet:_openScreensaver(). The applet can be freed and loaded
again, so the wrapper is (re)applied after every loadApplet("Clock"). All clock variants
(digital, analog, dot matrix, word clock) show the GlassSkin clock while GlassSkin is active.
--]]

local package, pcall, require, tonumber, type = package, pcall, require, tonumber, type
local os, string = os, string

local Framework   = require("jive.ui.Framework")
local Icon        = require("jive.ui.Icon")
local Label       = require("jive.ui.Label")
local Window      = require("jive.ui.Window")
local datetime    = require("jive.utils.datetime")
local log         = require("jive.utils.log").logger("applet.GlassSkin")

local jiveMain      = jiveMain
local appletManager = appletManager

local EVENT_CONSUME = jive.ui.EVENT_CONSUME
local EVENT_MOTION  = jive.ui.EVENT_MOTION

local M = {}

local _skinId
local _getBackground      -- function returning the blurred cover surface or nil


local function _timeText()
	if datetime:getHours() == "12" then
		return (string.gsub(os.date("%I:%M"), "^0", "")), os.date("%p")
	end
	return os.date("%H:%M"), ""
end


local function _dateText()
	-- "%A, %d. %B" -> localised day / month names, e.g. "Streda, 02. december"
	local s = datetime:getCurrentDate("%A, %d. %B")
	return (string.gsub(s, " 0(%d)%.", " %1."))
end


local function _alarmSet(player)
	local state = player and player:getAlarmState()
	return state == "set" or state == "active" or state == "snooze"
end


-- replacement for ClockApplet:_openScreensaver()
local function _open(applet, force)
	if tonumber(os.date("%Y")) < 2009 and not force then
		return       -- clock not set (same rule as the Clock applet)
	end

	local window = Window("glass_clock")
	window:setShowFrameworkWidgets(false)

	local bg = Icon("background")
	local image = _getBackground and _getBackground()
	if image then
		bg:setValue(image)
	end
	local dim = Icon("dim")         -- darkens the cover for a calm, readable clock

	local time = Label("time", "")
	local ampm = Label("ampm", "")
	local date = Label("date", "")
	local alarm = Icon("alarm")

	window:addWidget(bg)
	window:addWidget(dim)
	window:addWidget(time)
	window:addWidget(ampm)
	window:addWidget(date)
	window:addWidget(alarm)

	local Player = require("jive.slim.Player")
	local player = Player:getLocalPlayer()

	local lastMinute, lastAlarm
	local function update()
		local t, p = _timeText()
		if t ~= lastMinute then
			lastMinute = t
			time:setValue(t)
			ampm:setValue(p)
			date:setValue(_dateText())
		end
		local alarmStyle = _alarmSet(player) and "alarm" or "alarm_off"
		if alarmStyle ~= lastAlarm then
			lastAlarm = alarmStyle
			alarm:setStyle(alarmStyle)
		end
	end
	update()
	window:addTimer(1000, update)

	window:addListener(EVENT_MOTION, function()
		window:hide(Window.transitionNone)
		return EVENT_CONSUME
	end)

	local manager = appletManager:getAppletInstance("ScreenSavers")
	manager:screensaverWindow(window, nil, nil, nil, "Clock")

	window:show(Window.transitionFadeIn)
	return true
end


local function _patchClockApplet()
	local class = package.loaded["applets.Clock.ClockApplet"]
	if type(class) ~= "table" or class._glassPatched then
		return
	end
	local orig = class._openScreensaver
	class._openScreensaver = function(applet, clockType, windowStyle, force, ...)
		if (jiveMain:getSelectedSkin() or ""):find("^" .. _skinId) then
			local ok, res = pcall(_open, applet, force)
			if ok then
				return res
			end
			log:warn("GlassSkin clock failed, using the stock clock: ", res)
		end
		return orig(applet, clockType, windowStyle, force, ...)
	end
	class._glassPatched = true
end


function M.install(skinId, getBackground)
	_skinId = skinId
	_getBackground = getBackground
	if M._installed then
		return
	end
	M._installed = true

	local origLoad = appletManager.loadApplet
	appletManager.loadApplet = function(self, name, ...)
		local instance = origLoad(self, name, ...)
		if name == "Clock" and instance then
			local ok, err = pcall(_patchClockApplet)
			if not ok then
				log:warn("clock patch failed: ", err)
			end
		end
		return instance
	end
end


return M
