--[[
GlassSkin runtime artwork effects (no C changes required):

  * blurred cover as background of NowPlaying and of menus / lists
  * rounded NowPlaying artwork and rounded list thumbnails
  * square normalisation of non-square / transparent artwork (radio logos)
  * replacement of LMS' old UI icons by the skin's glass icons
  * alarm time picker: fade over the wheels, tap a value to select it
  * frosted (blurred) backdrop behind context menus

Jivelite has no API for any of this, so a few Jivelite functions are wrapped
(Icon.setValue, SlimServer.fetchArtwork, Window.show, Timeinput.addTimeInputWidgets,
ContextMenuWindow._capture).
Every wrapper checks that GlassSkin is the active skin and falls back to the original
behaviour on errors.
--]]

local ipairs, pairs, setmetatable, tostring, pcall, require = ipairs, pairs, setmetatable, tostring, pcall, require
local io, math = io, math
local os_remove = os.remove

local Framework   = require("jive.ui.Framework")
local Icon        = require("jive.ui.Icon")
local Surface     = require("jive.ui.Surface")
local Timer       = require("jive.ui.Timer")
local Window      = require("jive.ui.Window")

local Tokens      = require("applets.GlassSkin.Tokens")
local log         = require("jive.utils.log").logger("applet.GlassSkin")

local jiveMain    = jiveMain
local EVENT_CONSUME = jive.ui.EVENT_CONSUME

local M = {}


--------- BLURRED ARTWORK BACKGROUND (NowPlaying) ---------
--
-- Jivelite has no blur, but Surface:shrink() averages pixels and Surface:zoom(.., smooth)
-- interpolates. Shrinking the cover to ~16px and zooming it back to screen size gives a soft,
-- colourful background (like Apple Music). On top goes a static overlay (dim layer, dark halo
-- around the artwork, glass card) - see tools/generate_assets.py:np_overlay().
--
-- Hook point: every artwork arrives via Icon:setValue() (SlimServer:fetchArtwork). We wrap it
-- and react to icons styled "artwork" that live in a "nowplaying" window. The composed image
-- is shown by an extra Icon ("npblurbg", zOrder -1) added to that window.

local BLUR_SIZE = 16          -- target size of the shrunk cover, smaller = blurrier
local _hookInstalled = false
local _overlay = nil

local NP_ART_RADIUS = Tokens.NP_ART_RADIUS
local _npArt = { x = Tokens.NP_ART_X, y = Tokens.NP_ART_Y, size = Tokens.NP_ART_SIZE }
local _cfg = { skinId = "GlassSkin", imgpath = "applets/GlassSkin/images/" }

-- GlassSkin registers two skins from this applet: "GlassSkin" (list home) and "GlassSkinGrid"
local function _active()
	local id = jiveMain:getSelectedSkin()
	return id ~= nil and id:find("^" .. _cfg.skinId) ~= nil
end

local TMP_BMP = "/tmp/mds_corner.bmp"


-- Reads an uncompressed 24/32 bpp BMP (as written by SDL_SaveBMP) into { [y*w+x] = {r,g,b} }.
-- Lua cannot read Surface pixels directly; saveBMP + this parser is the way around it.
local function _readBMP(path)
	local f = io.open(path, "rb")
	if not f then
		return nil
	end
	local d = f:read("*a")
	f:close()
	if not d or #d < 54 or d:sub(1, 2) ~= "BM" then
		return nil
	end

	local function u32(o)
		local a, b, c, e = d:byte(o + 1, o + 4)
		return a + b * 256 + c * 65536 + e * 16777216
	end
	local function u16(o)
		local a, b = d:byte(o + 1, o + 2)
		return a + b * 256
	end

	local off, w, h, bpp = u32(10), u32(18), u32(22), u16(28)
	local topDown = false
	if h >= 2147483648 then
		h = 4294967296 - h
		topDown = true
	end
	local bytes = bpp / 8
	if bytes ~= 3 and bytes ~= 4 then
		return nil
	end
	local stride = math.floor((w * bpp + 31) / 32) * 4

	local px = {}
	for y = 0, h - 1 do
		local base = off + (topDown and y or (h - 1 - y)) * stride
		for x = 0, w - 1 do
			local b, g, r = d:byte(base + x * bytes + 1, base + x * bytes + 3)
			px[y * w + x] = { r, g, b }
		end
	end
	return px, w, h
end


-- SDL_gfx colour 0xRRGGBBAA as a signed 32 bit int (luaL_checkint is 32 bit on armv7)
local function _rgba(r, g, b, a)
	local c = ((r * 256 + g) * 256 + b) * 256 + a
	if c >= 2147483648 then
		c = c - 4294967296
	end
	return c
end


-- Rounds the corners of the artwork already blitted into canvas at (ax, ay, aw, ah).
-- bgCorners[i] holds the background pixels of corner i captured *before* the artwork was drawn;
-- pixels outside the arc are painted back with alpha = coverage (anti-aliased edge).
local function _roundCorners(canvas, bgCorners, ax, ay, aw, ah, r)
	local corners = {
		{ ax,          ay,          ax + r,      ay + r },        -- tl: origin, arc centre
		{ ax + aw - r, ay,          ax + aw - r, ay + r },        -- tr
		{ ax,          ay + ah - r, ax + r,      ay + ah - r },   -- bl
		{ ax + aw - r, ay + ah - r, ax + aw - r, ay + ah - r },   -- br
	}
	local SUB = 4
	for i, c in ipairs(corners) do
		local ox, oy, cx, cy = c[1], c[2], c[3], c[4]
		local bg = bgCorners[i]
		for y = 0, r - 1 do
			for x = 0, r - 1 do
				-- fraction of sub-samples outside the rounded corner
				local outside = 0
				for sy = 0, SUB - 1 do
					for sx = 0, SUB - 1 do
						local dx = ox + x + (sx + 0.5) / SUB - cx
						local dy = oy + y + (sy + 0.5) / SUB - cy
						if dx * dx + dy * dy > r * r then
							outside = outside + 1
						end
					end
				end
				if outside > 0 then
					local p = bg[y * r + x]
					if p then
						local a = math.floor(255 * outside / (SUB * SUB) + 0.5)
						canvas:pixel(ox + x, oy + y, _rgba(p[1], p[2], p[3], a))
					end
				end
			end
		end
	end
end


-- Draws img into canvas centred in the NowPlaying artwork box with rounded corners.
-- Returns true when the corners could be rounded.
local function _drawRoundedArtwork(canvas, img)
	local box = _npArt
	local aw, ah = img:getSize()
	if aw > box.size or ah > box.size then
		return false
	end
	local ax = box.x + math.floor((box.size - aw) / 2)
	local ay = box.y + math.floor((box.size - ah) / 2)
	local r = math.min(NP_ART_RADIUS, math.floor(math.min(aw, ah) / 2))

	-- capture background under the four corners
	local bgCorners = {}
	local origins = { { ax, ay }, { ax + aw - r, ay }, { ax, ay + ah - r }, { ax + aw - r, ay + ah - r } }
	for i, o in ipairs(origins) do
		local tmp = Surface:newRGB(r, r)
		canvas:blitClip(o[1], o[2], r, r, tmp, 0, 0)
		tmp:saveBMP(TMP_BMP)
		local px, w, h = _readBMP(TMP_BMP)
		if not px or w ~= r or h ~= r then
			os_remove(TMP_BMP)
			return false
		end
		bgCorners[i] = px
	end
	os_remove(TMP_BMP)

	img:blit(canvas, ax, ay)
	_roundCorners(canvas, bgCorners, ax, ay, aw, ah, r)
	return true
end

-- Window:addWidget() always moves the focus to the new widget (Jivelite FIXME), which would
-- steal scroll-wheel / key events from the menu. _addWidget() adds without touching focus.
local function _addWidgetKeepFocus(window, widget)
	if window._addWidget then
		window:_addWidget(widget)
	else
		local focus = window.focus
		window:addWidget(widget)
		if focus then
			window:focusWidget(focus)
		end
	end
end


--------- ROUNDED LIST THUMBNAILS ---------
-- Album covers in lists are rebuilt pixel by pixel into an RGBA surface with rounded,
-- anti-aliased corners (pixels read via saveBMP + _readBMP). Results are cached per source
-- surface (SlimServer caches the decoded thumbnails, so the same surface comes back).

local THUMB_RADIUS = Tokens.THUMB_RADIUS
local ART_TILE_RGB = Tokens.ART_TILE   -- backdrop for transparent / non-square artwork
local _roundedCache = setmetatable({}, { __mode = "k" })

local function _coverageInside(x, y, cx, cy, r)
	local SUB, inside = 4, 0
	for sy = 0, SUB - 1 do
		for sx = 0, SUB - 1 do
			local dx = x + (sx + 0.5) / SUB - cx
			local dy = y + (sy + 0.5) / SUB - cy
			if dx * dx + dy * dy <= r * r then
				inside = inside + 1
			end
		end
	end
	return inside / (SUB * SUB)
end

local function _roundThumb(img)
	local cached = _roundedCache[img]
	if cached then
		return cached
	end
	local iw, ih = img:getSize()
	if iw < 8 or ih < 8 or iw > 128 or ih > 128 then
		return img
	end
	-- opaque square first: logos may be non-square / transparent (saveBMP drops alpha)
	local w = math.max(iw, ih)
	local h = w
	local square = Surface:newRGB(w, w)
	square:filledRectangle(0, 0, w - 1, w - 1, _rgba(ART_TILE_RGB[1], ART_TILE_RGB[2], ART_TILE_RGB[3], 255))
	img:blit(square, math.floor((w - iw) / 2), math.floor((w - ih) / 2))
	square:saveBMP(TMP_BMP)
	local px, bw, bh = _readBMP(TMP_BMP)
	os_remove(TMP_BMP)
	if not px or bw ~= w or bh ~= h then
		return img
	end

	local r = THUMB_RADIUS
	local out = Surface:newRGBA(w, h)
	for y = 0, h - 1 do
		local cy = (y < r and r) or (y >= h - r and h - r) or nil
		for x = 0, w - 1 do
			local cx = (x < r and r) or (x >= w - r and w - r) or nil
			local cov = 1
			if cx and cy then
				cov = _coverageInside(x, y, cx, cy, r)
			end
			if cov > 0 then
				local p = px[y * w + x]
				out:pixel(x, y, _rgba(p[1], p[2], p[3], math.floor(255 * cov + 0.5)))
			end
		end
	end
	_roundedCache[img] = out
	return out
end


--------- BLURRED BACKGROUND FOR MENUS / LISTS ---------
-- Same blurred cover as NowPlaying (darker), shown by an extra Icon ("mdsmenubg", zOrder -100)
-- that is attached to list-like windows when they are shown.

local MENU_BG_STYLES = {
	home_menu = true, home_grid = true, text_list = true, icon_list = true, track_list = true, play_list = true,
	choose_player = true, multiline_text_list = true, help_list = true, information = true,
	help_info = true, error = true, text_only = true,
	input = true, input_time_12h = true, input_time_24h = true,
}
local _menuBgImage = nil
local _menuBgIcons = setmetatable({}, { __mode = "k" })
local _menuOverlay = nil

local function _attachMenuBg(window)
	if not _active() then
		return
	end
	if window._mdsMenuBg or not MENU_BG_STYLES[window:getStyle()] then
		return
	end
	local icon = Icon("mdsmenubg")
	_addWidgetKeepFocus(window, icon)
	window._mdsMenuBg = icon
	_menuBgIcons[icon] = true
	if _menuBgImage then
		icon:setValue(_menuBgImage)
	end
end

-- time picker (alarm, jive.ui.Timeinput): fade overlay above the wheels (see
-- s.time_input_fade) and tap-to-select - stock Jivelite ignores taps on a value
local function _enhanceTimeinput(timeinput)
	if not _active() then
		return
	end
	local fadeStyle = timeinput.ampmMenu and "time_input_fade" or "input_time_24h_fade"
	_addWidgetKeepFocus(timeinput.window, Icon(fadeStyle))

	for _, menu in ipairs({ timeinput.hourMenu, timeinput.minuteMenu, timeinput.ampmMenu }) do
		for i, item in ipairs(menu and menu.items or {}) do
			if item.text ~= "" then
				-- move the tapped value into the selection band (the middle row); the
				-- press has already selected item i, only the scroll position is set
				item.callback = function()
					local middle = menu:getMiddleIndex()
					if middle and middle ~= i then
						menu.selected = i
						menu.topItem = menu.topItem + (i - middle)
						menu:reLayout()
					end
					return EVENT_CONSUME
				end
			end
		end
	end
end

local function _setMenuBackground(blurred)
	local canvas = nil
	if blurred then
		local sw, sh = Framework:getScreenSize()
		canvas = Surface:newRGB(sw, sh)
		local bw, bh = blurred:getSize()
		blurred:blit(canvas, math.floor((sw - bw) / 2), math.floor((sh - bh) / 2))
		if not _menuOverlay then
			_menuOverlay = Surface:loadImage(_cfg.imgpath .. "Modern/menu_overlay.png")
		end
		if _menuOverlay then
			_menuOverlay:blit(canvas, 0, 0)
		end
	end
	_menuBgImage = canvas
	-- windows shown before this skin was initialised (e.g. the home menu) have no icon yet
	for _, window in ipairs(Framework.windowStack or {}) do
		_attachMenuBg(window)
	end
	for icon in pairs(_menuBgIcons) do
		icon:setValue(canvas)
	end
end


--------- SERVER UI ICONS ---------
-- LMS sends its own (old, glossy) PNG icons for some menu items. They are replaced by the
-- skin's glass icons, matched by file name.
-- keys: file name without extension; for generic "icon.png" files the plugin name is used
local SERVER_ICON_MAP = {
	playlistclear = "icon_playlist_clear",
	playlistsave  = "icon_playlist_save",
	albums        = "icon_ml_albums",
	artists       = "icon_ml_artist",
	composers     = "icon_ml_composers",
	genres        = "icon_ml_genres",
	years         = "icon_ml_years",
	newmusic      = "icon_ml_new_music",
	playlists     = "icon_ml_playlist",
	musicfolder   = "icon_ml_folder",
	search        = "icon_ml_search",
	favorites     = "icon_favorites",
	randomplay    = "icon_ml_random",
	songs         = "icon_ml_songs",
	podcasts      = "icon_podcasts",
	radiolocal    = "icon_radio_local",
	radiomusic    = "icon_radio_music",
	radionews     = "icon_radio_news",
	radiopresets  = "icon_radio_presets",
	radiosearch   = "icon_ml_search",
	radiosports   = "icon_radio_sports",
	radiotalk     = "icon_radio_talk",
	radioworld    = "icon_radio_world",
	-- plugins/<Name>/html/.../icon.png
	dontstopthemusic   = "icon_dstm",
	myapps             = "icon_my_apps",
	remotelibrary      = "icon_remote_library",
	sounds             = "icon_sounds",
	extendedbrowsemodes = "icon_mymusic",
	tunein             = "icon_tunein",
}
local _serverIconCache = {}

-- covers and station logos get rounded; LMS / plugin UI icons (glyph-like PNGs) do not
local function _isCoverArtId(iconId)
	iconId = tostring(iconId)
	if iconId:find("imageproxy", 1, true) or iconId:find("^https?:") then
		return true      -- remote artwork, e.g. radio station logos
	end
	return not (iconId:find("html/", 1, true) or iconId:find("plugins", 1, true)
		or iconId:find("images/", 1, true))
end

local function _serverIconReplacement(iconId)
	iconId = tostring(iconId)
	local name = iconId:match("([%w_%-]+)%.%a+$") or iconId:match("([%w_%-]+)$")
	if name and name:lower() == "icon" then
		name = iconId:match("plugins/([%w_%-]+)/")
	end
	local mapped = name and SERVER_ICON_MAP[name:lower()]
	if not mapped then
		return nil
	end
	if _serverIconCache[mapped] == nil then
		_serverIconCache[mapped] = Surface:loadImage(_cfg.imgpath .. "IconsResized/" .. mapped .. "_touch.png") or false
	end
	return _serverIconCache[mapped] or nil
end


--------- ARTWORK NORMALISATION ---------
-- Radio station logos are often not square and/or transparent. Every NowPlaying artwork is
-- therefore fitted onto an opaque square tile first; rounding, blur and the plain artwork icon
-- all use that tile. For a normal square album cover the result is identical.

local _normalizedCache = setmetatable({}, { __mode = "k" })

local function _normalizeArtwork(img)
	local cached = _normalizedCache[img]
	if cached then
		return cached
	end
	local w, h = img:getSize()
	-- NowPlaying requests 360px (art + text) or 480px (art only, = screen height)
	local box = (math.max(w, h) > 420) and 480 or 360
	local scale = math.min(box / w, box / h)
	local src = img
	if math.abs(scale - 1) > 0.01 then
		src = img:zoom(scale, scale, 1)
	end
	local sw, sh = src:getSize()

	local tile = Surface:newRGB(box, box)
	tile:filledRectangle(0, 0, box - 1, box - 1, _rgba(ART_TILE_RGB[1], ART_TILE_RGB[2], ART_TILE_RGB[3], 255))
	src:blit(tile, math.floor((box - sw) / 2), math.floor((box - sh) / 2))

	_normalizedCache[img] = tile
	_normalizedCache[tile] = tile
	return tile
end


-- Approximates a gaussian blur with what SDL_gfx offers: shrink (box average) and smooth zoom
-- (bilinear). A single 16px -> 800px zoom shows the 16x16 grid, so the small image is first
-- softened with a few zoom/shrink passes and enlarged in two steps.
local function _blur(img, sw, sh)
	local w, h = img:getSize()
	local factor = math.max(1, math.floor(math.min(w, h) / BLUR_SIZE))
	local small = img:shrink(factor, factor)
	for _ = 1, 2 do
		small = small:zoom(4, 4, 1):shrink(4, 4)
	end
	local mid = small:zoom(6, 6, 1):shrink(2, 2)          -- ~48px, smooth gradients
	local mw, mh = mid:getSize()
	local zoom = math.max(sw / mw, sh / mh)
	return mid:zoom(zoom, zoom, 1), mid
end


-- Context menus: Jivelite snapshots the screen and darkens it as the menu's backdrop
-- (ContextMenuWindow._capture). We blur that snapshot as well, so the menu floats over frosted
-- glass like an iOS context menu. A milder blur than the cover background: shapes stay readable.
local FROST_FACTOR = 16       -- 800x480 -> 50x30
local FROST_SHADE = 0x00000090

local function _frostedCapture(window)
	local sw, sh = Framework:getScreenSize()
	local img = Surface:newRGB(sw, sh)
	Framework:draw(img)
	local small = img:shrink(FROST_FACTOR, FROST_FACTOR)
	for _ = 1, 2 do                                      -- soften the box-average steps
		small = small:zoom(3, 3, 1):shrink(3, 3)
	end
	local out = Surface:newRGB(sw, sh)
	small:zoom(4, 4, 1):zoom(FROST_FACTOR / 4, FROST_FACTOR / 4, 1):blit(out, 0, 0)
	if not window.noShading then
		out:filledRectangle(0, 0, sw, sh, FROST_SHADE)
	end
	return out
end


-- the small blurred cover is kept on disk (a few kB), so after a restart the menus get the
-- last album's colours right away instead of the neutral wallpaper
local LAST_COVER = "glassskin_last_cover.bmp"

local function _lastCoverPath()
	local System = require("jive.System")
	return System:getUserDir() .. "/" .. LAST_COVER
end

local function _zoomToScreen(small)
	local sw, sh = Framework:getScreenSize()
	local w, h = small:getSize()
	local zoom = math.max(sw / w, sh / h)
	return small:zoom(zoom, zoom, 1)
end


local function _updateBlurBackground(icon, img, attempt)
	if not _active() then
		return
	end

	local window = icon:getWindow()
	if not window then
		-- the NowPlaying applet often fetches artwork before adding widgets to its window
		if attempt < 10 then
			local timer
			timer = Timer(150, function()
				_updateBlurBackground(icon, icon:getImage(), attempt + 1)
			end, true)
			timer:start()
		end
		return
	end

	if window:getStyle() ~= "nowplaying" then
		return
	end

	local bg = window._mdsBlurIcon
	if not bg then
		bg = Icon("npblurbg")
		_addWidgetKeepFocus(window, bg)
		window._mdsBlurIcon = bg
	end

	local round = window._mdsRoundArt
	if not round then
		round = Icon("npartround")
		_addWidgetKeepFocus(window, round)
		window._mdsRoundArt = round
	end

	if not img then
		bg:setValue(nil)        -- falls back to the static wallpaper (window bgImg)
		round:setValue(nil)     -- NowPlaying's own (square) artwork shows again
		_setMenuBackground(nil)
		return
	end

	local sw, sh = Framework:getScreenSize()
	local big, small = _blur(img, sw, sh)
	pcall(small.saveBMP, small, _lastCoverPath())
	local bw, bh = big:getSize()

	local canvas = Surface:newRGB(sw, sh)
	big:blit(canvas, math.floor((sw - bw) / 2), math.floor((sh - bh) / 2))

	_setMenuBackground(big)

	if not _overlay then
		_overlay = Surface:loadImage(_cfg.imgpath .. "Modern/np_overlay.png")
	end
	if _overlay then
		_overlay:blit(canvas, 0, 0)
	end

	-- rounded artwork: drawn into the canvas, then the artwork box is cut out into the
	-- "npartround" icon which sits above NowPlaying's own square artwork (zOrder 5)
	local okRound, rounded = pcall(_drawRoundedArtwork, canvas, img)
	if okRound and rounded then
		local box = _npArt
		local crop = Surface:newRGB(box.size, box.size)
		canvas:blitClip(box.x, box.y, box.size, box.size, crop, 0, 0)
		round:setValue(crop)
	else
		if not okRound then
			log:warn("rounded artwork failed: ", rounded)
		end
		round:setValue(nil)
	end

	bg:setValue(canvas)
end

-- menus: background from the cover saved by the previous run (see LAST_COVER)
local function _restoreLastCover()
	local f = io.open(_lastCoverPath(), "rb")
	if not f then
		return
	end
	f:close()
	local small = Surface:loadImage(_lastCoverPath())
	if small then
		_setMenuBackground(_zoomToScreen(small))
	end
end


function M.install(cfg)
	for k, v in pairs(cfg or {}) do
		_cfg[k] = v
	end
	if not _menuBgImage then
		-- deferred: during skin init GlassSkin is not the selected skin yet, so the
		-- windows already on the stack (home menu) would be skipped
		Timer(500, function()
			if _menuBgImage then
				return
			end
			local ok, err = pcall(_restoreLastCover)
			if not ok then
				log:warn("restoring the last cover failed: ", err)
			end
		end, true):start()
	end

	if _hookInstalled then
		return
	end
	_hookInstalled = true

	local origSetValue = Icon.setValue
	Icon.setValue = function(icon, img, ...)
		if img and icon._mdsRound and _active() then
			local ok, rounded = pcall(_roundThumb, img)
			if ok and rounded then
				img = rounded
			elseif not ok then
				log:warn("rounded thumbnail failed: ", rounded)
			end
		end
		if img and icon:getStyle() == "artwork" and _active() then
			local ok, normalized = pcall(_normalizeArtwork, img)
			if ok and normalized then
				img = normalized
			elseif not ok then
				log:warn("artwork normalisation failed: ", normalized)
			end
		end
		local r = origSetValue(icon, img, ...)
		if icon:getStyle() == "artwork" then
			local ok, err = pcall(_updateBlurBackground, icon, img, 0)
			if not ok then
				log:warn("blurred background failed: ", err)
			end
		end
		return r
	end

	-- artwork requests: remember whether the icon shows a cover (-> rounded) and swap
	-- old server UI icons for the skin's own
	local SlimServer = require("jive.slim.SlimServer")
	local origFetch = SlimServer.fetchArtwork
	SlimServer.fetchArtwork = function(server, iconId, icon, size, imgFormat, ...)
		if icon and _active() then
			local replacement = _serverIconReplacement(iconId)
			if replacement then
				icon._mdsRound = false
				server:cancelArtwork(icon)
				icon:setValue(replacement)
				return
			end
			-- every artwork thumbnail except the big NowPlaying cover
			icon._mdsRound = (icon:getStyle() ~= "artwork") and _isCoverArtId(iconId)
		end
		return origFetch(server, iconId, icon, size, imgFormat, ...)
	end

	-- blurred cover background behind menus / lists
	local Timeinput = require("jive.ui.Timeinput")
	local origAddTimeInputWidgets = Timeinput.addTimeInputWidgets
	Timeinput.addTimeInputWidgets = function(timeinput, ...)
		local r = origAddTimeInputWidgets(timeinput, ...)
		local ok, err = pcall(_enhanceTimeinput, timeinput)
		if not ok then
			log:warn("time picker enhancement failed: ", err)
		end
		return r
	end

	local ContextMenuWindow = require("jive.ui.ContextMenuWindow")
	local origCapture = ContextMenuWindow._capture
	ContextMenuWindow._capture = function(window, ...)
		if _active() then
			local ok, img = pcall(_frostedCapture, window)
			if ok and img then
				return img
			end
			log:warn("frosted context menu backdrop failed: ", img)
		end
		return origCapture(window, ...)
	end

	local origShow = Window.show
	Window.show = function(window, ...)
		local ok, err = pcall(_attachMenuBg, window)
		if not ok then
			log:warn("menu background failed: ", err)
		end
		return origShow(window, ...)
	end
end


-- blurred cover of the current / last album (with the menu overlay), nil before the first cover
function M.getMenuBackground()
	return _menuBgImage
end


-- NowPlaying artwork box (set by GlassSkinApplet:skin())
function M.setNowPlayingBox(x, y, size)
	_npArt = { x = x, y = y, size = size }
end


return M
