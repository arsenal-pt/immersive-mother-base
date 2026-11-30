"""Preserve full, exactly representable staff numbers in the mod's Lua 5.1 text output."""
import argparse
from pathlib import Path


MARKER = b"local function serialize(v,lua)"
OLD_VALUE = b'if t=="boolean"or t=="number"then return tostring(v)end'
NEW_VALUE = b'if t=="boolean"or t=="number"then return serializedScalarText(v)end'
OLD_KEY = b'serialize(tostring(k),false)'
NEW_KEY = b'serialize(serializedScalarText(k),false)'
SCALAR = b'''local function serializedScalarText(value)
 -- Lua 5.1 tostring can round large staff IDs. These integers are exact in a double.
 if type(value)=="number" and (value>=1e14 or value<=-1e14)
  and math.abs(value)<=9007199254740991 and value==math.floor(value) then
  return string.format("%.0f",value)
 end
 return tostring(value)
end
'''


def corrected(source):
    line_end = b"\r\n" if b"\r\n" in source else b"\n"
    before_serializer = SCALAR.replace(b"\n", line_end) + MARKER
    if before_serializer in source:
        if (source.count(before_serializer), source.count(NEW_VALUE), source.count(NEW_KEY)) != (1,1,1):
            raise ValueError("The existing exact-number serializer is incomplete")
        return source
    if any(source.count(text) != 1 for text in (MARKER, OLD_VALUE, OLD_KEY)):
        raise ValueError("Unrecognized NpcLife serializer")
    return source.replace(MARKER, before_serializer).replace(OLD_VALUE, NEW_VALUE).replace(OLD_KEY, NEW_KEY)


def write_candidate(source, destination):
    if source.resolve() == destination.resolve():
        raise ValueError("Use a separate output for the corrected runtime")
    data = corrected(source.read_bytes())
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        if destination.read_bytes() != data:
            raise ValueError("A different candidate occupies the destination")
    else:
        with destination.open("xb") as stream:
            stream.write(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    write_candidate(args.source, args.destination)
