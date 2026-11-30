-- Run with Lua 5.1, an original InfSoldierFaceAndBody.lua, and the training add-on.
local registryPath, addonPath = assert(arg[1]), assert(arg[2])
local key = "IMB_TRAINING_DDS3_BLADE_R"
local stem = "imb_training_dds3_blade_r"
local newForm = "/Assets/tpp/fova/chara/dds/" .. stem .. ".fv2"
local newPack = "/Assets/tpp/pack/fova/chara/dds/" .. stem .. ".fpk"
local originalForm = "/Assets/tpp/fova/chara/dds/dds3_main0_v00.fv2"
local originalPack = "/Assets/tpp/pack/fova/chara/dds/dds3_main0_v00.fpk"

local function tableSize(t)
  local count = 0
  for _ in pairs(t) do count = count + 1 end
  return count
end

local function run(enabled, otherBody)
  local enum = {dds3_main0_v00 = 142}
  local original = {originalForm, originalPack}
  local bodyRow = {142, 0, 0}
  local data = {bodyFova = {original}, bodyDefinition = {bodyRow}, faceDefinition = {}, fovaFileTable = {}}
  for _, kind in ipairs({"faceFova", "faceDecoFova", "hairFova", "hairDecoFova"}) do
    data[kind] = {}
    data.fovaFileTable[kind] = {maxCount = 1}
  end
  if otherBody then
    data.bodyFova[2] = {"/fixture/prior.fv2", "/fixture/prior.fpk"}
    data.bodyDefinition[2] = {200, 1, 0}
    enum.prior = 200
  end
  local oldCount = #data.bodyFova
  local lastId = data.bodyDefinition[oldCount][1]
  data.fovaFileTable.bodyFova = {maxCount = oldCount + 1}
  local function quiet() end
  local env = setmetatable({
    TppEnemyBodyId = enum,
    EnemyFova = {INVALID_FOVA_VALUE = 32767},
    InfCore = {Log = quiet, LogFlow = quiet, PrintInspect = quiet},
    InfUtil = {
      GetFileName = function(path) return path:match("([^/]+)$") end,
      StripExt = function(name) return (name:gsub("%.[^.]+$", "")) end,
    },
  }, {__index = _G})
  local registry = setfenv(assert(loadfile(registryPath)), env)()
  if enabled then
    -- Load the actual data-only module. A game command or global write must fail.
    local dataEnvironment = setmetatable({}, {__newindex = function() error("unexpected add-on global") end})
    local addon = setfenv(assert(loadfile(addonPath)), dataEnvironment)()
    assert(tableSize(addon) == 2 and #addon.bodyFova == 1 and tableSize(addon.bodyDefinitions) == 1)
    assert(addon.bodyFova[1][1] == newForm and addon.bodyFova[1][2] == newPack)
    assert(addon.bodyDefinitions[key].bodyFova == stem .. ".fv2")
    registry.fovaInfos[stem] = addon
  end
  registry.Setup(data)
  assert(data.bodyFova[1] == original and original[1] == originalForm and original[2] == originalPack)
  assert(data.bodyDefinition[1] == bodyRow and bodyRow[1] == 142 and bodyRow[2] == 0 and bodyRow[3] == 0)
  assert(enum.dds3_main0_v00 == 142)
  if otherBody then
    assert(enum.prior == 200 and data.bodyDefinition[2][1] == 200)
  end
  if enabled then
    local added = data.bodyDefinition[oldCount + 1]
    assert(#data.bodyFova == oldCount + 1 and #data.bodyDefinition == oldCount + 1)
    assert(added[1] == lastId + 1 and added[2] == oldCount and added[3] == 0)
    assert(enum[key] == added[1] and registry.bodyDefinitions[key].bodyId == added[1])
    assert(registry.bodyDefinitions[added[1]] == key)
    assert(registry.bodyFova[stem .. ".fv2"] == oldCount)
    return added[1]
  end
  assert(#data.bodyFova == oldCount and #data.bodyDefinition == oldCount and enum[key] == nil)
  return 0
end

assert(_VERSION == "Lua 5.1")
assert(run(false, false) == 0)
assert(run(true, false) == 143)
assert(run(true, true) == 201)
print("PASS optional training form: baseline preserved, dynamic fixture IDs 143 and 201")
