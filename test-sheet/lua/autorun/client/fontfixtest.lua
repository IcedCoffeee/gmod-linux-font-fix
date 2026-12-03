--[[---------------------------------------------------------
    Garry's Mod Linux font fix: before / after test sheet

    Put in garrysmod/lua/autorun/client/.
    Console command: fontfixtest

    Screenshot on the stock module, run install.sh, reopen and
    screenshot again. Compare the two images side by side.
-----------------------------------------------------------]]

local FAMILIES = {
    "Tahoma",       -- DermaDefault, ClientScheme dialog font
    "Verdana",      -- Default, HudDefault
    "Trebuchet MS", -- Trebuchet18/24, TTT
    "Arial",        -- DefaultUnderline fallback
    "Courier New",  -- DebugFixed
    "Helvetica",    -- scheme base, no fallback on stock
}

local WEIGHTS = { 100, 200, 300, 400, 500, 600, 700, 800, 900 }

-- Latin-1, Latin Extended-A, Greek, Cyrillic, combining marks, symbols
local CHARSET = "Àé Žluť Ελληνικά Привет ͜ʖ ✓ ←"

local SAMPLE = "Aa Bb 123"

local BLACK = Color(0, 0, 0)
local WHITE = Color(255, 255, 255)

local function fontKey(family)
    return family:gsub("%s", "")
end

local fontsCreated = false

local function createFonts()
    if fontsCreated then return end
    fontsCreated = true

    for _, family in ipairs(FAMILIES) do
        local key = fontKey(family)

        for _, weight in ipairs(WEIGHTS) do
            surface.CreateFont("fft_" .. key .. "_w" .. weight, {
                font      = family,
                size      = 20,
                weight    = weight,
                antialias = true,
            })
        end

        surface.CreateFont("fft_" .. key .. "_roman", {
            font      = family,
            size      = 20,
            weight    = 400,
            italic    = false,
            antialias = true,
        })

        surface.CreateFont("fft_" .. key .. "_italic", {
            font      = family,
            size      = 20,
            weight    = 400,
            italic    = true,
            antialias = true,
        })

        surface.CreateFont("fft_" .. key .. "_charset", {
            font      = family,
            size      = 18,
            weight    = 400,
            antialias = true,
        })
    end

    surface.CreateFont("fft_label", {
        font      = "Tahoma",
        size      = 15,
        weight    = 400,
        antialias = true,
    })

    surface.CreateFont("fft_heading", {
        font      = "Tahoma",
        size      = 15,
        weight    = 700,
        antialias = true,
    })
end

local function openSheet()
    createFonts()

    local width = math.min(ScrW() * 0.92, 1240)

    local frame = vgui.Create("DFrame")
    frame:SetTitle("Font fix: before / after")
    frame:SetSize(width, 400)
    frame:MakePopup()

    local sheet = vgui.Create("DPanel", frame)
    sheet:Dock(FILL)
    sheet:DockMargin(8, 4, 8, 4)
    sheet.Paint = function(_, w, h)
        surface.SetDrawColor(WHITE)
        surface.DrawRect(0, 0, w, h)
    end

    local labelWidth = 120
    local padding    = 10
    local left       = labelWidth + padding
    local cellWidth  = (width - 16 - left - padding) / #WEIGHTS
    local y          = 6

    local function addLabel(x, atY, w, h, text, font)
        local label = sheet:Add("DLabel")
        label:SetPos(x, atY)
        label:SetSize(w, h)
        label:SetFont(font or "fft_label")
        label:SetText(text)
        label:SetTextColor(BLACK)
        return label
    end

    local function addHeading(text)
        y = y + 8
        addLabel(0, y, width, 18, text, "fft_heading")
        y = y + 18
    end

    -- WEIGHTS: one row per family, one column per GDI weight
    addHeading("WEIGHTS")

    for column, weight in ipairs(WEIGHTS) do
        addLabel(left + (column - 1) * cellWidth, y, cellWidth, 16, tostring(weight))
    end
    y = y + 16

    for _, family in ipairs(FAMILIES) do
        local key = fontKey(family)
        addLabel(0, y + 2, labelWidth, 18, family)

        for column, weight in ipairs(WEIGHTS) do
            addLabel(left + (column - 1) * cellWidth, y - 2, cellWidth, 24,
                "Aa", "fft_" .. key .. "_w" .. weight)
        end

        y = y + 24
    end

    -- ITALIC: roman and italic side by side
    addHeading("ITALIC")

    addLabel(left, y, 200, 16, "roman")
    addLabel(left + 210, y, 200, 16, "italic")
    y = y + 18

    for _, family in ipairs(FAMILIES) do
        local key = fontKey(family)
        addLabel(0, y + 2, labelWidth, 18, family)
        addLabel(left, y - 2, 200, 24, SAMPLE, "fft_" .. key .. "_roman")
        addLabel(left + 210, y - 2, 200, 24, SAMPLE, "fft_" .. key .. "_italic")
        y = y + 24
    end

    -- CHARSET: one line of mixed scripts per family
    addHeading("CHARSET")

    for _, family in ipairs(FAMILIES) do
        local key = fontKey(family)
        addLabel(0, y + 2, labelWidth, 18, family)
        addLabel(left, y - 2, width - left - padding, 22, CHARSET, "fft_" .. key .. "_charset")
        y = y + 22
    end

    -- DEFAULT FONTS: the engine's own fonts, which stock never gives a fallback
    addHeading("DEFAULT FONTS")

    addLabel(0, y + 2, labelWidth, 18, "DermaDefault")
    addLabel(left, y - 2, width - left - padding, 22, CHARSET, "DermaDefault")
    y = y + 22

    addLabel(0, y + 2, labelWidth, 18, "DermaDefaultBold")
    addLabel(left, y - 2, width - left - padding, 22, CHARSET, "DermaDefaultBold")
    y = y + 22

    addLabel(0, y + 2, labelWidth, 18, "Helvetica")
    addLabel(left, y - 2, width - left - padding, 22, CHARSET, "fft_Helvetica_charset")
    y = y + 22

    frame:SetTall(y + 56)
    frame:SetPos((ScrW() - width) / 2, math.max(0, (ScrH() - frame:GetTall()) / 2))

    return frame
end

concommand.Add("fontfixtest", openSheet)
openSheet()
