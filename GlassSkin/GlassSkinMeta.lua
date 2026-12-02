--[[
=head1 NAME

applets.GlassSkin.GlassSkinMeta

=head1 DESCRIPTION

Glass: a modern touch skin for 800x480 displays (Raspberry Pi 7" touchscreen).
Engine and widget structure derived from JogglerSkin; layout and graphics redesigned.

=head2 Asset bundle

Jivelite's Applet Installer cannot extract zip files with sub-directories (its zip sink calls
:close() on the 'DIR' marker string after the first directory entry). The installer package is
therefore flat: the Lua files plus assets.zip holding fonts/ and images/. On start-up this meta
extracts assets.zip next to itself and deletes it. A manual install (folder copied as-is, no
assets.zip) needs no extraction.

=cut
--]]

local io, type, pcall, require = io, type, pcall, require

local oo            = require("loop.simple")
local os            = require("os")

local AppletMeta    = require("jive.AppletMeta")
local System        = require("jive.System")

local jiveMain      = jiveMain


module(...)
oo.class(_M, AppletMeta)


local ASSETS = "applets/GlassSkin/assets.zip"


-- creates every directory of a relative path ("a/b/c/") below base
local function _mkdirs(lfs, base, relpath)
	local path = base
	for part in relpath:gmatch("[^/]+/") do
		path = path .. part
		if not lfs.attributes(path) then
			lfs.mkdir(path)
		end
	end
end


local function _extractAssets()
	local archive = System:findFile(ASSETS)
	if not archive then
		return
	end

	local lfs   = require("lfs")
	local zip   = require("zipfilter")
	local ltn12 = require("ltn12")

	local base = archive:match("^(.*/)")
	local fh = nil

	local sink = function(chunk)
		if chunk == nil then
			if fh then
				fh:close()
				fh = nil
			end
		elseif type(chunk) == "table" then
			if fh then
				fh:close()
				fh = nil
			end
			local name = chunk.filename
			if name:sub(-1) == "/" then
				_mkdirs(lfs, base, name)
			else
				_mkdirs(lfs, base, name:match("^(.*/)") or "")
				fh = io.open(base .. name, "wb")
			end
		elseif fh then
			fh:write(chunk)
		end
		return 1
	end

	local src = io.open(archive, "rb")
	if not src then
		return
	end
	local ok, err = ltn12.pump.all(ltn12.source.file(src), ltn12.sink.chain(zip.filter(), sink))
	if ok then
		os.remove(archive)      -- piCorePlayer keeps /home in RAM + backup: don't keep both copies
	else
		log:error("GlassSkin: extracting ", archive, " failed: ", err)
	end
end


function jiveVersion(self)
	return 1, 1
end

function defaultSettings(self)
	return {}
end

function registerApplet(self)
	local ok, err = pcall(_extractAssets)
	if not ok then
		log:error("GlassSkin: asset extraction failed: ", err)
	end

	jiveMain:registerSkin(self:string("GLASS_SKIN_GRID"), "GlassSkin", "skinGrid", "GlassSkinGrid")
	jiveMain:registerSkin(self:string("GLASS_SKIN"), "GlassSkin", "skin", "GlassSkin")

	-- other skins do not know "home_grid": give the root home window its normal style back
	if not jiveMain._glassHomeHook then
		jiveMain._glassHomeHook = true
		local origSelect = jiveMain.setSelectedSkin
		jiveMain.setSelectedSkin = function(main, skinId, ...)
			local r = origSelect(main, skinId, ...)
			if skinId ~= "GlassSkinGrid" and main.window and main.window:getStyle() == "home_grid" then
				main.window:setStyle("home_menu")
			end
			return r
		end
	end
end


--[[

=head1 LICENSE

Derived from JogglerSkin (Copyright 2010 Logitech, BSD licensed).

=cut
--]]
