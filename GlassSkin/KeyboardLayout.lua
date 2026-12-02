--[[
GlassSkin on-screen keyboard height.

jive.ui.Keyboard sizes keys from the screen width only (key height = key width - 3), so on
800x480 the four rows end ~45px above the bottom of the screen. Its _layout() is a plain module
function called as a method, so we wrap it: after the original layout the rows are stretched
to fill the keyboard's own bounds. Widths and x positions stay untouched.

Only active while GlassSkin is the selected skin; any error keeps the original layout.
--]]

local ipairs, pcall, require = ipairs, pcall, require
local math = math

local Framework   = require("jive.ui.Framework")
local log         = require("jive.utils.log").logger("applet.GlassSkin")

local jiveMain    = jiveMain

local M = {}

local BOTTOM_GAP = 4      -- same as the keyboard's side border (s.keyboard.border)

local _installed = false


local function _stretchRows(keyboard)
	local rows = keyboard.keyboard
	if not rows or #rows == 0 then
		return
	end
	-- the keyboard's own bounds may extend below the screen: stop BOTTOM_GAP above its edge
	local _, top, _, height = keyboard:getBounds()
	local _, screenH = Framework:getScreenSize()
	height = math.min(height, screenH - BOTTOM_GAP - top)
	local rowH = math.floor(height / #rows)
	if rowH <= 0 then
		return
	end
	for i, row in ipairs(rows) do
		local y = top + (i - 1) * rowH
		for _, key in ipairs(row) do
			local x, _, w = key:getBounds()
			key:setBounds(x, y, w, rowH)
		end
	end
end


function M.install(skinId)
	if _installed then
		return
	end
	_installed = true

	local Keyboard = require("jive.ui.Keyboard")
	local origLayout = Keyboard._layout
	Keyboard._layout = function(self, ...)
		local r = origLayout(self, ...)
		if (jiveMain:getSelectedSkin() or ""):find("^" .. skinId) then
			local ok, err = pcall(_stretchRows, self)
			if not ok then
				log:warn("keyboard layout failed: ", err)
			end
		end
		return r
	end
end


return M
