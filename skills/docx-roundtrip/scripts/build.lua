local widths = {}
local f = io.open("data/table-widths.txt")
if f then
  for line in f:lines() do
    local row, sum = {}, 0
    for n in line:gmatch("%d+") do
      row[#row + 1] = tonumber(n)
      sum = sum + tonumber(n)
    end
    widths[#widths + 1] = { row = row, sum = sum }
  end
  f:close()
end

local table_styles = {}
local sf = io.open("data/table-styles.txt")
if sf then
  for line in sf:lines() do
    table_styles[#table_styles + 1] = line
  end
  sf:close()
end

local empties = {}
local ef = io.open("data/empty-paragraphs.txt")
if ef then
  for line in ef:lines() do
    empties[#empties + 1] = line
  end
  ef:close()
end

-- the run properties of each line break in the original, in order; used only when the number of breaks has not changed
local break_props = {}
local bf = io.open("data/breaks.txt")
if bf then
  for line in bf:lines() do
    break_props[#break_props + 1] = line
  end
  bf:close()
end
local exact_breaks, break_count = false, 0

local apply, count = false, 0

local function check(doc)
  local n, breaks = 0, 0
  doc:walk({ Table = function() n = n + 1 end, LineBreak = function() breaks = breaks + 1 end })
  exact_breaks = #break_props > 0 and breaks == #break_props
  apply = n == #widths
  if #widths > 0 and not apply then
    io.stderr:write("build.lua: the document has " .. n .. " tables but table-widths.txt lists " .. #widths .. "; widths not applied\n")
  end
end

local function fit(el)
  count = count + 1
  local changed = false
  local style = table_styles[count]
  if apply and style and style ~= "" then
    el.attributes["custom-style"] = style
    changed = true
  end
  local w = widths[count]
  if apply and w and w.sum > 0 and #w.row == #el.colspecs then
    local specs = {}
    for k, spec in ipairs(el.colspecs) do
      specs[k] = { spec[1], w.row[k] / w.sum }
    end
    el.colspecs = specs
    changed = true
  end
  if changed then
    return el
  end
end

local function toc(el)
  if el.format == "html" then
    local n = el.text:match("^%s*<!%-%-%s*P(%d+)%s*%-%->%s*$")
    if n and empties[tonumber(n)] then
      return pandoc.RawBlock("openxml", empties[tonumber(n)])
    end
    local close, b = el.text:match("^%s*<!%-%-%s*(/?)TEXTBOX (%d+)%s*%-%->%s*$")
    if b then
      return pandoc.RawBlock("openxml", "<w:p><w:r><w:t>TXBX" .. (close == "/" and "END" or "BEGIN") .. b .. "END</w:t></w:r></w:p>")
    end
  end
  if el.format == "html" and el.text:match("^%s*<!%-%-%s*TOC%s*%-%->%s*$") then
    local t = io.open("template/toc.xml")
    if t then
      local xml = t:read("a")
      t:close()
      return pandoc.RawBlock("openxml", xml)
    end
  end
end

-- with the same number of breaks as the original, each gets its own run properties back
local function exact_break()
  if not exact_breaks then
    return nil
  end
  break_count = break_count + 1
  local pr = break_props[break_count]
  return pandoc.RawInline("openxml", "<w:r>" .. (pr ~= "" and ("<w:rPr>" .. pr .. "</w:rPr>") or "") .. "<w:br/></w:r>")
end

-- Pandoc writes a line break as a bare run; inside a styled span it gets that span's style, as it had in the original
local function styled_breaks(el)
  local style = el.attributes["custom-style"]
  if not style then
    return nil
  end
  return el:walk({
    LineBreak = function()
      return pandoc.RawInline("openxml", '<w:r><w:rPr><w:rStyle w:val="' .. style .. '"/></w:rPr><w:br/></w:r>')
    end,
  })
end

-- Pandoc moves a trailing break out of its span; a break beside a styled span takes that span's style
local function styled_run(style)
  return pandoc.RawInline("openxml", '<w:r><w:rPr><w:rStyle w:val="' .. style .. '"/></w:rPr><w:br/></w:r>')
end

local function neighbour_breaks(inlines)
  local out, changed = {}, false
  for i, el in ipairs(inlines) do
    out[i] = el
    if el.t == "LineBreak" then
      local before, after = inlines[i - 1], inlines[i + 1]
      local style = (before and before.t == "Span" and before.attributes["custom-style"]) or (after and after.t == "Span" and after.attributes["custom-style"])
      if style then
        out[i] = styled_run(style)
        changed = true
      end
    end
  end
  if changed then
    return out
  end
end

local function raw_inline(el)
  if el.format == "html" then
    local n = el.text:match("^<!%-%-%s*X(%d+)%s*%-%->$")
    if n then
      return pandoc.RawInline("openxml", "<!--RAWX" .. n .. "-->")
    end
  end
end

return { { Pandoc = check }, { Table = fit, RawBlock = toc, RawInline = raw_inline }, { LineBreak = exact_break }, { Span = styled_breaks }, { Inlines = neighbour_breaks } }
