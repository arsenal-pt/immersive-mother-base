-- Versioned authored military callsigns; identities and old aliases remain stable.
local N={version=2,style="military_callsign_v2"}
local male={"Elias","Jonah","Theo","Caleb","Miles","Owen","Daniel","Isaac","Felix","Samuel","Adrian","Lewis"}
local female={"Maya","Ada","Nora","Leah","Iris","Lena","Eva","Naomi","Clara","Ruth","Anna","Mira"}
local neutral={"Alex","Jordan","Morgan","Robin","Casey","Avery","Taylor","Reese","Quinn","Cameron","Jamie","Rowan"}
local surnames={"Mercer","Ward","Hayes","Morgan","Reed","Bennett","Ellis","Brooks","Palmer","Sutton","Dawson","Shaw","Price","Rowan","Grant","Porter"}
local adjectives={"Amber","Arctic","Black","Brave","Bronze","Cold","Copper","Crimson","Desert","Echo","Frost","Ghost","Golden","Granite","Iron","Jade","Night","Onyx","Red","Royal","Shadow","Silent","Silver","Steel","Stone","Storm","Swift","Thunder","White","Wild","Winter","Young"}
local animals={"Badger","Bear","Bison","Boar","Bull","Cobra","Condor","Coyote","Eagle","Falcon","Fox","Hawk","Heron","Hornet","Jackal","Jaguar","Kestrel","Kite","Lion","Lynx","Mamba","Mantis","Orca","Osprey","Owl","Panther","Puma","Raven","Rhino","Shark","Tiger","Wolf"}
local function hash(s)local v=17;for i=1,#s do v=(v*131+s:byte(i))%2147483647 end;return v end
local function mix(h)for i=1,3 do h=(h*48271+101)%2147483647 end;return h end
function N.Valid(v)return type(v)=="string"and #v>=2 and #v<=80 and not v:find("[%z\1-\31\127]")end
function N.Legacy(identity,def)
 local first=def.gender=="male"and male or(def.gender=="female"and female or neutral)
 local h=hash(identity);local title=def.role=="doctor"and"Dr. "or(def.role=="nurse"and"Nurse "or"")
 return title..first[h%#first+1].." "..surnames[math.floor(h/#first)%#surnames+1]
end
function N.Create(saved)
 local state={names={},metadata={},migrated=0}
 for identity,name in pairs(saved and saved.names or{})do
  if type(identity)=="string"and identity:match("^ih_person_")and N.Valid(name)then
   state.names[identity]=name;local old=saved.nameMetadata and saved.nameMetadata[identity]
   if type(old)=="table"then
    local meta={style=old.style,aliases={}}
    if meta.style~="manual"and meta.style~=N.style then meta.style=nil end
    for _,alias in ipairs(type(old.aliases)=="table"and old.aliases or{})do if N.Valid(alias)and #meta.aliases<8 then meta.aliases[#meta.aliases+1]=alias end end
    state.metadata[identity]=meta
   end
  end
 end
 return state
end
local function allocate(state,identity)
 local used={};for key,name in pairs(state.names)do if key~=identity then used[name]=true end end
 local h=mix(hash(identity.."/military/v2"));local index=h%1024
 for turn=0,1023 do
  local n=(index+turn*157)%1024;local value=adjectives[math.floor(n/32)+1].." "..animals[n%32+1]
  if not used[value]then return value end
 end
 -- Only relevant after an unusually large historical population; no actor ID in names.
 local base=adjectives[math.floor(index/32)+1].." "..animals[index%32+1]
 local suffix=mix(hash(identity.."/radio"))%10000
 while used[base.." "..suffix]do suffix=suffix+1 end
 return base.." "..suffix
end
local function ensure(state,identity,def)
 if def.named then return def.named end
 local old=state.names[identity];local meta=state.metadata[identity]
 if old and meta and(meta.style=="manual"or meta.style==N.style)then return old end
 if old and old~=N.Legacy(identity,def)then state.metadata[identity]={style="manual",aliases=meta and meta.aliases or{}};return old end
 local value=allocate(state,identity);local aliases=meta and meta.aliases or{}
 if old and old~=value then aliases[#aliases+1]=old;state.migrated=state.migrated+1 end
 state.names[identity]=value;state.metadata[identity]={style=N.style,aliases=aliases};return value
end
function N.Prepare(state,people)
 -- Sorting new/migrating identities makes allocation insensitive to input roster order.
 local list={};for _,p in ipairs(people or{})do if p.def and not p.def.named and p.name and p.name:match("^ih_person_")then list[#list+1]=p end end
 table.sort(list,function(a,b)return a.name<b.name end)
 for _,p in ipairs(list)do ensure(state,p.name,p.def)end
end
function N.Resolve(state,identity,def)
 if def.named then return def.named,"existing named game character"end
 local value=ensure(state,identity,def);local meta=state.metadata[identity]
 return value,meta.style=="manual"and"personal simulation name override"or"authored military simulation callsign; not a native saved employee name"
end
function N.Metadata(state,identity,def)
 if def.named then return {style="canonical_named_character",aliases={}}end
 local meta=state.metadata[identity]or{};local aliases={};for i,v in ipairs(meta.aliases or{})do aliases[i]=v end
 return {style=meta.style or N.style,aliases=aliases,migrationVersion=N.version}
end
function N.Set(state,identity,value)
 assert(type(identity)=="string"and identity:match("^ih_person_"),"only ordinary IH simulation names may change")
 assert(N.Valid(value),"display name must be 2-80 UTF-8 bytes without controls")
 local old=state.names[identity];local meta=state.metadata[identity]or{aliases={}}
 if old and old~=value and #meta.aliases<8 then meta.aliases[#meta.aliases+1]=old end
 state.names[identity]=value;meta.style="manual";state.metadata[identity]=meta
end
function N.Save(state)
 local out={version=N.version,names={},nameMetadata={}}
 for key,value in pairs(state.names)do out.names[key]=value;out.nameMetadata[key]=N.Metadata(state,key,{})end
 return out
end
function N.Summary(state)local n=0;for _ in pairs(state.names)do n=n+1 end;return {version=N.version,style=N.style,retainedIdentities=n,migratedThisSession=state.migrated,previousNamesRetainedAsAliases=true}end
return N
